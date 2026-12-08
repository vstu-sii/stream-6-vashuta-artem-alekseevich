export default {
  source: { type: "plantuml", path: "./docs/architecture/containers.puml" },
  rules: {
    acyclic: true,
    dbPerService: true,
    crud: false, // SQLite встроена в сервис проекта. См. ADR-001.
    apiGateway: false, // У веб-клиента единственная точка входа в прикладной API.
  },
};
