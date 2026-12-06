"""Validate the closed JSON Schema subset generated from the approved role prompts."""
import json
import math
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[1] / "references"

def load_contracts():
    return json.loads((REFERENCE / "contracts.json").read_text(encoding="utf-8"))

def validate_contract(contract, envelope):
    def visit(schema, value, path):
        if "$ref" in schema:
            name = schema["$ref"].removeprefix("#/$defs/")
            return visit(contract["$defs"][name], value, path)
        if "anyOf" in schema:
            problems = []
            for option in schema["anyOf"]:
                try:
                    visit(option, value, path)
                    return
                except ValueError as error:
                    problems.append(str(error))
            raise ValueError(" or ".join(dict.fromkeys(problems)))
        if "const" in schema:
            literal = schema["const"]
            if type(value) is not type(literal) or value != literal:
                raise ValueError(f"{path} must equal {literal!r}")
            return
        kind = schema["type"]
        expected = {"object": dict, "array": list, "null": type(None), "boolean": bool, "string": str}
        if kind == "number":
            if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
                raise ValueError(f"{path} must be a finite number")
            return
        if type(value) is not expected[kind]:
            raise ValueError(f"{path} must be {kind}")
        if kind == "array":
            for index, item in enumerate(value):
                visit(schema["items"], item, f"{path}[{index}]")
        if kind == "object":
            properties = schema["properties"]
            missing = set(schema["required"]) - value.keys()
            extra = value.keys() - properties.keys()
            if missing or extra:
                raise ValueError(f"{path}: missing {sorted(missing)}, unexpected {sorted(extra)}")
            for name, child_schema in properties.items():
                visit(child_schema, value[name], f"{path}.{name}")
    visit(contract, envelope, "result")
