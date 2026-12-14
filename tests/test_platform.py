"""Testes da própria plataforma: o golden path gera o que promete."""
import json
import pathlib
import re

import yaml

from scripts.render_template import render

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "backstage/templates/python-service"
SKELETON = TEMPLATE / "skeleton"


def load_values(name):
    return yaml.safe_load((ROOT / "tests" / name).read_text())


def render_to(tmp_path, values_file):
    out = tmp_path / "svc"
    render(SKELETON, out, load_values(values_file))
    return out


def yaml_docs(path):
    return [d for d in yaml.safe_load_all(path.read_text()) if d]


def test_every_skeleton_value_is_provided_by_the_template():
    template = yaml.safe_load((TEMPLATE / "template.yaml").read_text())
    fetch = next(s for s in template["spec"]["steps"] if s["action"] == "fetch:template")
    provided = set(fetch["input"]["values"])
    used = set()
    for f in SKELETON.rglob("*"):
        if f.is_file():
            used |= set(re.findall(r"values\.([a-zA-Z]+)", f.read_text()))
    assert used <= provided, f"valores usados sem origem no template: {used - provided}"


def test_service_without_database(tmp_path):
    out = render_to(tmp_path, "values-e2e.yaml")
    kust = yaml.safe_load((out / "deploy/base/kustomization.yaml").read_text())
    assert "database.yaml" not in kust["resources"]
    labels = kust["labels"][0]["pairs"]
    assert labels["platform.idp/owner"] == "payments-team"
    assert labels["platform.idp/tier"] == "tier-1"
    assert "envFrom" not in (out / "deploy/base/deployment.yaml").read_text()
    for f in out.rglob("*.yaml"):
        yaml_docs(f)  # todo YAML gerado é válido


def test_service_with_database_gets_claim_and_secret(tmp_path):
    out = render_to(tmp_path, "values-db.yaml")
    kust = yaml.safe_load((out / "deploy/base/kustomization.yaml").read_text())
    assert "database.yaml" in kust["resources"]
    claim = yaml.safe_load((out / "deploy/base/database.yaml").read_text())
    assert claim["kind"] == "AppDatabase"
    assert claim["spec"]["parameters"]["size"] == "medium"
    assert claim["spec"]["writeConnectionSecretToRef"]["name"] == "ledger-api-db-conn"
    deploy = yaml.safe_load((out / "deploy/base/deployment.yaml").read_text())
    env_from = deploy["spec"]["template"]["spec"]["containers"][0]["envFrom"]
    assert env_from == [{"secretRef": {"name": "ledger-api-db-conn"}}]
    kinds = [d["kind"] for d in yaml_docs(out / "catalog-info.yaml")]
    assert kinds == ["Component", "Resource"]


def test_slo_target_follows_tier(tmp_path):
    out = render_to(tmp_path, "values-e2e.yaml")
    slo = yaml.safe_load((out / "slo.yaml").read_text())
    assert slo["spec"]["objectives"][0]["target"] == 0.999
    out2 = render_to(tmp_path, "values-db.yaml")
    slo2 = yaml.safe_load((out2 / "slo.yaml").read_text())
    assert slo2["spec"]["objectives"][0]["target"] == 0.995


def test_gitops_config_matches_applicationset(tmp_path):
    out = render_to(tmp_path, "values-e2e.yaml")
    cfg = json.loads((out / "gitops/config.json").read_text())
    appset = yaml.safe_load((ROOT / "gitops/argocd/services-applicationset.yaml").read_text())
    used = set(re.findall(r"\{\{ \.(\w+) \}\}", json.dumps(appset["spec"]["template"])))
    assert used <= set(cfg), f"ApplicationSet usa campos ausentes no config.json: {used - set(cfg)}"
    for existing in (ROOT / "gitops/services").glob("*/config.json"):
        assert set(json.loads(existing.read_text())) == set(cfg)


def test_crossplane_composition_covers_every_xrd_enum():
    xrd = yaml.safe_load((ROOT / "crossplane/apis/appdatabase/definition.yaml").read_text())
    props = xrd["spec"]["versions"][0]["schema"]["openAPIV3Schema"]["properties"]["spec"]["properties"]["parameters"]["properties"]
    comp = yaml.safe_load((ROOT / "crossplane/apis/appdatabase/composition-azure.yaml").read_text())
    patches = [p for r in comp["spec"]["pipeline"][0]["input"]["resources"] for p in r.get("patches", [])]
    for p in patches:
        field = p.get("fromFieldPath", "")
        if not field.startswith("spec.parameters."):
            continue
        enum = props[field.split(".")[-1]].get("enum")
        for t in p.get("transforms", []):
            if t["type"] == "map":
                assert set(t["map"]) == set(enum), f"{field}: map não cobre {set(enum) - set(t['map'])}"
