"""Offline lab evaluator: stdlib only, no network, inference, GPU, or automatic judge."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def validate(value, schema, path='$'):
    """Validate only the JSON Schema keywords used by the shipped schema."""
    errors=[]
    types={'object':dict,'array':list,'string':str,'integer':int,'boolean':bool}
    typ=schema.get('type')
    if typ and type(value) is not types[typ]:
        return [f'{path}: expected {typ}']
    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{path}: invalid enum value')
    if typ=='object':
        for field in schema.get('required',[]):
            if field not in value: errors.append(f'{path}: missing {field}')
        properties=schema.get('properties',{})
        if schema.get('additionalProperties') is False:
            for field in set(value)-set(properties): errors.append(f'{path}: unexpected {field}')
        for field,child in value.items():
            if field in properties: errors.extend(validate(child,properties[field],f'{path}.{field}'))
    if typ=='array':
        if len(value)<schema.get('minItems',0): errors.append(f'{path}: too few items')
        if schema.get('uniqueItems') and len({json.dumps(v,sort_keys=True,ensure_ascii=False) for v in value})!=len(value): errors.append(f'{path}: duplicate values')
        for idx,child in enumerate(value): errors.extend(validate(child,schema['items'],f'{path}[{idx}]'))
    if typ=='string' and len(value)<schema.get('minLength',0): errors.append(f'{path}: empty string')
    return errors


def parse_response(text):
    stripped=text.strip()
    fence=re.fullmatch(r'```(?:json)?\s*\n([\s\S]*?)\n```',stripped)
    if fence: stripped=fence.group(1)
    return json.loads(stripped)


def check_sources(result,messages):
    lookup={m['id']:m['text'] for m in messages}
    details=[]
    for entity in result['items']:
        good=all(c['message_id'] in lookup and c['quote'] and c['quote'] in lookup[c['message_id']] for c in entity['sources'])
        details.append(dict(key=entity['key'],valid=good))
    return details


def semantic_counts(pred,gold,review):
    if not review.get('reviewer') or not review.get('reviewed_at'):
        raise ValueError('reviewer and reviewed_at must be filled')
    if type(review.get('summary_supported')) is not bool or type(review.get('history_correct')) is not bool:
        raise ValueError('summary_supported/history_correct require true or false')
    pk={p['key']:p for p in pred['items']}
    gk={g['key']:g for g in gold['items']}
    matches=review.get('matches',[])
    ps=[m['pred_key'] for m in matches]; gs=[m['gold_key'] for m in matches]
    if len(ps)!=len(set(ps)) or len(gs)!=len(set(gs)):
        raise ValueError('semantic matching must be one-to-one')
    if not set(ps)<=set(pk) or not set(gs)<=set(gk):
        raise ValueError('unknown item key in review')
    cm=review.get('clarification_matches',[])
    pi=[m['pred_index'] for m in cm]; gi=[m['gold_index'] for m in cm]
    if any(type(i) is not int for i in pi+gi): raise ValueError('question indexes must be integers')
    if len(pi)!=len(set(pi)) or len(gi)!=len(set(gi)): raise ValueError('question matching must be one-to-one')
    if any(i<0 or i>=len(pred['clarifications']) for i in pi) or any(i<0 or i>=len(gold['clarifications']) for i in gi):
        raise ValueError('question index outside range')
    state_correct=sum(pk[m['pred_key']]['state']==gk[m['gold_key']]['state'] for m in matches)
    required={k for k,v in gk.items() if v['state'] in ('active','changed')}
    north_star=required<=set(gs) and set(pk)<=set(ps)
    return dict(tp=len(matches),pred=len(pk),gold=len(gk),state_correct=state_correct,
                clarification_tp=len(cm),clarification_pred=len(pred['clarifications']),clarification_gold=len(gold['clarifications']),
                north_star=int(north_star),summary_supported=int(review['summary_supported']),history_correct=int(review['history_correct']))


def ratio(a,b):
    return a/b if b else None


def read_bound_review(path,response_sha256):
    review=read_json(path)
    if review.get('response_sha256')!=response_sha256:
        raise ValueError('Review response hash missing or stale; re-review the actual response')
    return review


def aggregate(rows,prompt):
    selected=[r for r in rows if r['prompt_id']==prompt]
    ready=bool(selected) and all(r['status'] in ('reviewed','format_rejected') for r in selected)
    counts=Counter(r['status'] for r in selected)
    answer=dict(expected=len(selected),statuses=dict(counts),complete=ready)
    if not ready:
        answer['metrics']=None
        return answer
    totals=Counter()
    for row in selected: totals.update(row['counts'])
    answer['metrics']=dict(recall=ratio(totals['tp'],totals['gold']),precision=ratio(totals['tp'],totals['pred']),
        state_accuracy=ratio(totals['state_correct'],totals['tp']),
        clarification_recall=ratio(totals['clarification_tp'],totals['clarification_gold']),
        clarification_precision=ratio(totals['clarification_tp'],totals['clarification_pred']),
        north_star=ratio(totals['north_star'],len(selected)),summary_supported=ratio(totals['summary_supported'],len(selected)),
        history_correct=ratio(totals['history_correct'],len(selected)),
        format_valid=ratio(sum(r['format_valid'] for r in selected),len(selected)),
        source_valid=ratio(sum(r.get('source_valid_count',0) for r in selected),totals['pred']))
    answer['counts']=dict(totals)
    return answer


def evaluate(root):
    root=Path(root)
    data=root/'data/experiments/lab1'
    manifest=read_json(data/'manifest.json')
    source=read_json(data/'cases.json')
    schema=read_json(root/'schemas/lab1-output.schema.json')
    meta=read_json(data/'run-metadata.json')
    cases={c['id']:c for c in source['cases']}
    rows=[]
    for run in manifest['runs']:
        row={k:run[k] for k in ('run_id','prompt_id','case_id','after_batch')}
        row.update(status='missing_response',format_valid=False,errors=[])
        if sha(root/run['request'])!=run['request_sha256']:
            raise ValueError(f'Request changed: {run["run_id"]}; do not mix edited inputs with the fixed protocol')
        response=root/run['response']
        if not response.exists() or not response.read_text(encoding='utf-8-sig').strip():
            rows.append(row); continue
        row['response_sha256']=sha(response)
        case=cases[run['case_id']]
        gold=next(v for v in case['expected_versions'] if v['after_batch']==run['after_batch'])
        try:
            pred=parse_response(response.read_text(encoding='utf-8-sig'))
            errors=validate(pred,schema)
            if not errors:
                keys=[p['key'] for p in pred['items']]
                if len(keys)!=len(set(keys)): errors.append('duplicate item keys')
                for change,values in pred['changes'].items():
                    if not set(values)<=set(keys): errors.append(f'unknown change key: {change}')
                for q in pred['clarifications']:
                    if not set(q['related_keys'])<=set(keys): errors.append('unknown related key')
            if errors: raise ValueError('; '.join(errors))
        except (ValueError,TypeError,KeyError) as exc:
            row.update(status='format_rejected',errors=[str(exc)],counts=dict(tp=0,pred=0,gold=len(gold['items']),state_correct=0,
                clarification_tp=0,clarification_pred=0,clarification_gold=len(gold['clarifications']),north_star=0,summary_supported=0,history_correct=0))
            rows.append(row); continue
        row['format_valid']=True
        sources=check_sources(pred,[m for m in case['messages'] if m['batch']<=run['after_batch']])
        row['source_checks']=sources
        row['source_valid_count']=sum(c['valid'] for c in sources)
        row['status']='awaiting_review'
        reviewfile=root/run['review']
        if reviewfile.exists():
            try:
                review=read_bound_review(reviewfile,row['response_sha256'])
                row['counts']=semantic_counts(pred,gold,review)
                row['status']='reviewed'
                row['reviewer']=review['reviewer']
                row['review_sha256']=sha(reviewfile)
            except (ValueError,KeyError,TypeError) as exc:
                row['errors'].append(f'Review incomplete: {exc}')
        rows.append(row)
    statuses=Counter(r['status'] for r in rows)
    metadata_complete=bool(meta.get('model_label') and meta.get('collected_at') and meta.get('operator'))
    summary=dict(expected_runs=len(rows),received=sum(r['status']!='missing_response' for r in rows),statuses=dict(statuses),
                 metadata_complete=metadata_complete,all_runs_evaluated=all(r['status'] in ('reviewed','format_rejected') for r in rows) and metadata_complete,
                 reviewers=dict(Counter(r['reviewer'] for r in rows if r.get('reviewer'))),
                 prompts={pid:aggregate(rows,pid) for pid in ('P0','P1')})
    result=dict(summary=summary,runs=rows,dataset_version=source['version'],dataset_source_sha256=source['source_sha256'])
    report=data/'reports'
    report.mkdir(parents=True,exist_ok=True)
    (report/'evaluation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    text='# Проверка реальных прогонов лабораторной 1\n\n'
    text+=f'Ответов получено: **{summary["received"]}/{summary["expected_runs"]}**. Сведения о модели и сборе: **{"заполнены" if metadata_complete else "не заполнены"}**.\n\n'
    text+='Обработка сохранённых результатов: **'+('завершена' if summary['all_runs_evaluated'] else 'ожидает реальных ответов и/или смыслового ревью')+'**. Отсутствующие ответы не считаются экспериментами.\n\n'
    text+='Проверяющие: '+json.dumps(summary['reviewers'],ensure_ascii=False)+'. Смысловое ревью ассистентом не является независимой человеческой разметкой или калиброванным judge.\n\n'
    text+='| Прогон | Статус | Валидный формат | Ошибки |\n|---|---|---|---|\n'
    for r in rows:
        err='; '.join(r['errors']).replace('|','/').replace('\n',' ')
        text+=f'| {r["run_id"]} | {r["status"]} | {"да" if r["format_valid"] else "нет/не получен"} | {err} |\n'
    text+='\n## Метрики\n\n'
    for pid,info in summary['prompts'].items():
        text+=f'### {pid}\n\n'
        if info['metrics'] is None: text+='Не рассчитаны: не все ответы и смысловые оценки получены.\n\n'
        else:
            for k,v in info['metrics'].items(): text+=f'- {k}: {v:.4f}\n' if v is not None else f'- {k}: не определено (нулевой знаменатель)\n'
            text+='\n'
    text+='Смысловое сопоставление выполняет проверяющий. Код проверяет схему, источники и арифметику. Невалидный результат считается отвергнутым приложением: 0 извлечённых пунктов, все эталонные пункты пропущены. Нельзя интерпретировать высокую precision при нулевом числе принятых пунктов. p95/API-cost/GPU-speed не измеряются этим отчётом.\n'
    (report/'evaluation.md').write_text(text,encoding='utf-8')
    with (report/'runs.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['run_id','prompt_id','case_id','after_batch','status','format_valid','source_valid_count'])
        writer.writeheader()
        writer.writerows({k:r.get(k,'') for k in writer.fieldnames} for r in rows)
    return dict(summary=summary,report_path=str(report/'evaluation.md'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    print(json.dumps(evaluate(args.root),ensure_ascii=False,indent=2))
