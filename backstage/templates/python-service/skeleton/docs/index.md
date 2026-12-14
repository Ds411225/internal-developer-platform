# ${{ values.name }}

${{ values.description }}

| | |
|---|---|
| Dono | ${{ values.owner }} |
| Sistema | ${{ values.system }} |
| Criticidade | ${{ values.tier }} |
| Banco | {% if values.database %}PostgreSQL (${{ values.databaseSize }}) via Crossplane{% else %}não usa{% endif %} |

Criado pelo golden path `python-service` da Internal Developer Platform: CI, deploy GitOps
pelo Argo CD e políticas da plataforma já vêm configurados.
