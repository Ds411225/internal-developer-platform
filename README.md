# 🧭 Internal Developer Platform: golden path com Backstage, Crossplane, Argo CD e Kyverno

[![platform-ci](https://github.com/Ds411225/internal-developer-platform/actions/workflows/platform-ci.yml/badge.svg)](https://github.com/Ds411225/internal-developer-platform/actions/workflows/platform-ci.yml)

**Do formulário ao pod em produção, sem ticket para o time de plataforma.** Um desenvolvedor escolhe o template no Backstage e recebe um serviço com repositório, CI com scan e assinatura, deploy GitOps, banco PostgreSQL por autoatendimento e SLO definido pela criticidade, tudo dentro dos guardrails da plataforma.

![Arquitetura](docs/architecture.png)

> **O CI prova a plataforma funcionando a cada commit:** ele gera um serviço pelo template, roda os testes dele, sobe um cluster Kubernetes (kind) com Kyverno, faz o deploy, chama a API e confirma que workloads fora do padrão são recusados na admissão. Também executa a composição do Crossplane e confere o que um banco "tier-1 medium" vira no Azure.

---

## 🎯 Por que uma IDP

| Sem plataforma | Com esta IDP |
|---|---|
| Novo serviço = dias de tickets (repo, pipeline, namespace, banco, DNS) | Formulário de 3 passos no Backstage; o resto é automático |
| Cada time inventa seu pipeline | Um workflow reutilizável (`golden-path-ci.yml`): melhorias chegam a todos de uma vez |
| Banco pedido por e-mail para o time de infra | `AppDatabase` do Crossplane: o time pede "medium, tier-1" e a plataforma decide SKU, HA e backup |
| Revisão manual de YAML para segurança | Kyverno barra na admissão: sem dono, sem limites, root, `:latest` ou registry desconhecido |
| Ninguém sabe de quem é o pod que caiu | Labels obrigatórios ligam cada pod ao time e ao tier no catálogo |

## 🏗️ Como funciona

```
Dev ──► Backstage: template "Serviço Python (golden path)"
          │  nome · time dono · sistema · tier · precisa de banco?
          ├─► publish:github ............ repositório com app, testes, Dockerfile, Kustomize, SLO, TechDocs
          ├─► PR no GitOps da plataforma  gitops/services/<nome>/config.json
          └─► catalog:register .......... Component (+ Resource do banco) no catálogo
                     │ merge do PR
                     ▼
Argo CD ApplicationSet (git files generator) ──► Application <nome>-dev ──► namespace gerenciado
                     │
                     ▼
Kubernetes ── Kyverno (admissão) ── valida: dono/tier · requests/limits/probes · registry · non-root
          └── Kyverno (generate) ── cria: ResourceQuota + NetworkPolicy default-deny no namespace
          └── Crossplane ── AppDatabase → Azure PostgreSQL Flexible Server (SKU, HA e backup por tier)

Repositório do serviço ── golden-path-ci.yml (reutilizável): Ruff · Pytest · build · Trivy · push · Cosign
```

## 📦 O que um serviço recebe ao nascer

| Item | Detalhe |
|---|---|
| Código | FastAPI com `/healthz` e `/readyz`, testes já passando |
| Imagem | Multi-stage, non-root, sem setuptools/ensurepip |
| Deploy | Kustomize base + overlays dev/prod: HPA, PDB, probes, read-only FS, `drop: ALL` |
| Labels | `platform.idp/owner`, `platform.idp/tier`, `backstage.io/kubernetes-id` em todos os pods |
| SLO | OpenSLO: 99,9% (tier-1), 99,5% (tier-2), 99% (tier-3) |
| Banco (opcional) | Claim `AppDatabase` + Secret de conexão injetado no Deployment |
| CI | `uses: .../golden-path-ci.yml@main` |
| Docs | TechDocs (`mkdocs.yml` + `docs/`), CODEOWNERS |

## 🛡️ Guardrails (Kyverno, modo Enforce)

| Política | Barra quando |
|---|---|
| `require-ownership-labels` | pod sem dono ou com tier fora de tier-1/2/3 |
| `require-resources-and-probes` | sem requests/limits ou sem readiness/liveness |
| `restrict-images` | imagem fora de `ghcr.io/ds411225/` ou com `:latest` |
| `require-pod-security` | root, privilegiado, escalonamento ou capabilities sem `drop: ALL` |
| `generate-namespace-defaults` | gera ResourceQuota + NetworkPolicy default-deny em todo namespace gerenciado |

## 🗄️ Banco por autoatendimento (Crossplane)

| Parâmetro | small | medium | large |
|---|---|---|---|
| SKU | D2ds_v5 | D4ds_v5 | D8ds_v5 |
| Storage | 32 GB | 128 GB | 512 GB |

| Tier | HA | Backup | Geo-redundante |
|---|---|---|---|
| tier-1 | ZoneRedundant | 35 dias | sim |
| tier-2 | SameZone | 14 dias | não |
| tier-3 | SameZone | 7 dias | não |

## 🔁 CI da plataforma (`platform-ci`)

| Job | O que prova |
|---|---|
| unit | O template só usa valores que o formulário fornece; com e sem banco gera o que promete; SLO segue o tier; o serviço gerado passa em Ruff + Pytest |
| manifests | Os dois sabores do golden path e os manifests do Argo CD/Kyverno são válidos (kubeconform) |
| policies | Kyverno CLI: o pod correto passa e o inseguro falha em todas as regras |
| crossplane | `crossplane render` executa a function de verdade e confere SKU, storage, HA e backup |
| e2e | kind + Kyverno: deploy do serviço gerado, chamada HTTP, quota e NetworkPolicy gerados, workloads fora do padrão recusados |

## 📁 Estrutura

```
backstage/catalog/            times, sistemas, API do Crossplane
backstage/templates/python-service/   template + skeleton do golden path
crossplane/apis/appdatabase/  XRD + Composition Azure (pipeline com function-patch-and-transform)
gitops/argocd/                ApplicationSet, AppProject e apps da própria plataforma
gitops/services/              um config.json por serviço (criado pelo PR do template)
policies/                     guardrails Kyverno + testes do CLI
scripts/render_template.py    renderiza o skeleton fora do Backstage (usado no CI)
.github/workflows/            platform-ci (com e2e) e golden-path-ci (reutilizável)
```

## ▶️ Rodando localmente

```bash
pip install jinja2 pyyaml pytest
pytest -q                                                    # testes da plataforma
python scripts/render_template.py --values tests/values-db.yaml --out /tmp/ledger-api
docker run --rm -v "$PWD:/work" -w /work ghcr.io/kyverno/kyverno-cli:v1.15.0 test policies/tests
```

## 🗺️ Próximos passos

- [ ] Scorecards no Backstage (DORA, cobertura, idade das dependências)
- [ ] Composition local com CloudNativePG para ambientes efêmeros por PR
- [ ] Migrar as políticas para `ValidatingPolicy` (CEL, Kyverno 1.20+)
- [ ] Templates para Go e Java
- [ ] Dia 2 do golden path: base dos manifests como componente versionado (Kustomize remoto / Helm library) com Renovate abrindo PR nos serviços existentes
- [ ] Teste de upgrade no CI: atualizar um serviço gerado pela versão anterior do template e validar o deploy
- [ ] Rollout das políticas em `Audit` num cluster de homologação (Policy Reports) antes do `Enforce`
- [ ] Exceções como `PolicyException` versionadas, com dono e data de expiração

## 👤 Autor

**Dionatan da Silva Mello**, DevOps / SRE / Platform Engineering
[LinkedIn](https://www.linkedin.com/in/dionatan-smello-217575383/) · [GitHub](https://github.com/Ds411225)

Licença MIT.
