"""Synthetic software fixtures only; never model outputs or lab quality evidence."""
import copy
import importlib.util
import unittest
import tempfile
import json
from pathlib import Path

spec=importlib.util.spec_from_file_location('lab1_eval',Path(__file__).with_name('lab1_eval.py'))
lab=importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)

class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.pred={'summary':'Увеличить логотип','items':[{'key':'p1','kind':'edit','element':'Логотип','action':'Увеличить','state':'active','sources':[{'message_id':'m1','quote':'Увеличь логотип'}]}], 'clarifications':[], 'changes':{'added':['p1'],'changed':[],'cancelled':[]}}
        self.gold={'items':[{'key':'g1','state':'active'},{'key':'g2','state':'active'}],'clarifications':[]}
        self.review={'reviewer':'software-fixture','reviewed_at':'fixture-not-a-run','matches':[{'pred_key':'p1','gold_key':'g1'}],'clarification_matches':[],'summary_supported':True,'history_correct':True}

    def test_missing_runs_cannot_show_perfect_metrics(self):
        answer=lab.aggregate([{'prompt_id':'P0','status':'missing_response'}],'P0')
        self.assertIsNone(answer['metrics'])
        self.assertFalse(answer['complete'])

    def test_partial_recall_and_north_star(self):
        count=lab.semantic_counts(self.pred,self.gold,self.review)
        self.assertEqual(lab.ratio(count['tp'],count['gold']),.5)
        self.assertEqual(count['north_star'],0)
        self.assertEqual(count['state_correct'],1)

    def test_duplicate_mapping_cannot_inflate_recall(self):
        self.review['matches'].append({'pred_key':'p1','gold_key':'g2'})
        with self.assertRaisesRegex(ValueError,'one-to-one'):
            lab.semantic_counts(self.pred,self.gold,self.review)

    def test_source_requires_existing_message_and_exact_quote(self):
        messages=[{'id':'m1','text':'Увеличь логотип'}]
        self.assertTrue(lab.check_sources(self.pred,messages)[0]['valid'])
        self.pred['items'][0]['sources'][0]['quote']='Сделай фон красным'
        self.assertFalse(lab.check_sources(self.pred,messages)[0]['valid'])
        self.pred['items'][0]['sources'][0]={'message_id':'future-m2','quote':'Увеличь логотип'}
        self.assertFalse(lab.check_sources(self.pred,messages)[0]['valid'])

    def test_parser_does_not_repair_bad_outputs(self):
        self.assertEqual(lab.parse_response('```json\n{"a": 1}\n```'),{'a':1})
        with self.assertRaises(ValueError): lab.parse_response('Here is JSON: {"a":1}')

    def test_schema_rejects_new_unagreed_state(self):
        root=Path(__file__).resolve().parents[1]
        schema=lab.read_json(root/'schemas/lab1-output.schema.json')
        self.assertEqual(lab.validate(self.pred,schema),[])
        self.pred['items'][0]['state']='approved'
        self.assertTrue(lab.validate(self.pred,schema))

    def test_undefined_denominator_is_not_one(self):
        self.assertIsNone(lab.ratio(0,0))

    def test_review_cannot_be_reused_after_response_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture-review.json'
            path.write_text(json.dumps({'response_sha256':'old-response'}))
            with self.assertRaisesRegex(ValueError,'stale'):
                lab.read_bound_review(path,'new-response')
            self.assertEqual(lab.read_bound_review(path,'old-response')['response_sha256'],'old-response')

if __name__=='__main__': unittest.main()
