---
name: python-coding
description: Use when writing, reviewing, refactoring, or testing Python code; covers naming, functions, enums, classes, dataclasses, typing, antipatterns, and test design.
---

# Python Coding

Use this workflow for Python implementation and review work. Prefer the smallest design that makes the behavior explicit, testable, and consistent with the surrounding code. Follow PEP 8 and keep the result compatible with the repository's configured Ruff rules when Ruff is enabled.

## Workflow

1. Read the local module, neighboring tests, and project configuration before changing code. Preserve existing public APIs unless the task requires a breaking change.
2. State the behavior being added or corrected and identify the smallest owner of that behavior.
3. Choose the simplest suitable data and control-flow model using the patterns below.
4. Implement with explicit names, narrow responsibilities, and type hints where they clarify a contract.
5. Add or update focused tests for normal behavior, boundary conditions, invalid input, and important failure paths.
6. Run the narrowest relevant test first, then the project's full test, type-check, and lint commands when available.
7. Review the diff for accidental API changes, duplicated logic, weak assertions, and unrelated formatting churn.

## Naming

- Use `snake_case` for modules, functions, methods, variables, and parameters.
- Use `PascalCase` for classes, exceptions, and type aliases that are class-like.
- Use `UPPER_SNAKE_CASE` for module-level constants.
- Name values after their meaning, not their type: `water_points` is better than `list_data`.
- Use verbs for functions that perform work (`load_points`, `validate_tags`) and nouns for values (`point_count`, `settings`).
- Use predicate names such as `is_valid`, `has_coordinates`, or `can_import` for booleans.
- Avoid one-letter names except for tiny, conventional local scopes such as `x` and `y` coordinates or a short comprehension.
- Avoid vague names such as `data`, `value`, `thing`, `process`, `handle`, or `utils` when a domain name is available.
- Do not encode types in names (`points_list`, `name_string`) or add meaningless suffixes (`_helper`, `_manager`) to hide unclear responsibilities.

## Functions

- Give each function one clear responsibility and keep side effects visible.
- Prefer small functions with a useful name over deeply nested conditionals.
- Put required inputs before optional inputs and use keyword-only parameters for options when that improves call-site clarity.
- Return a consistent type. Do not mix a value, `None`, and unrelated sentinel values unless the contract explicitly requires it.
- Validate at the boundary, then keep internal code based on established invariants.
- Raise a specific built-in or domain exception with a useful message. Do not use bare `except:` or silently swallow errors.
- Avoid boolean flag parameters that make one function represent unrelated modes. Split the behavior or use a strategy object when the branches have different responsibilities.
- Avoid hidden I/O, global mutation, and time-dependent behavior in functions that can otherwise be pure. Inject clocks, clients, and paths when tests need control.
- Use comprehensions for simple transformations only. Use a loop or a named helper when the logic has branching, side effects, or multiple concepts.

## Enums

- Use an enum when a closed set of named values has domain meaning or should be validated as a unit.
- Use `StrEnum` when supported by the project Python version and values must serialize as strings; otherwise use `class Status(str, Enum)` when that matches local conventions.
- Give members stable, meaningful names and explicit values when values cross a storage, API, or configuration boundary.
- Keep enum behavior small. Add methods only for behavior intrinsic to the enum, not unrelated workflow logic.
- Do not use an enum for an open-ended set, arbitrary configuration, or values that have no behavior beyond a constant mapping.
- Do not compare enum members to unrelated strings throughout the code. Convert at the boundary or use the enum consistently.

## Classes

- Introduce a class when state and behavior belong together, an invariant must be maintained, or a protocol needs a clear implementation.
- Keep classes cohesive and favor composition over inheritance for shared behavior.
- Make dependencies explicit in `__init__`; avoid service locators and mutable class attributes used as hidden global state.
- Keep constructors cheap and unsurprising. Do not perform network calls, database writes, or other substantial I/O in `__init__` unless the class contract clearly requires it.
- Prefer public methods that express domain actions over exposing internal mutable collections.
- Use `@property` for derived or controlled access, not merely to wrap every attribute.
- Avoid classes that only group unrelated functions, classes with dozens of optional arguments, and inheritance hierarchies created only to reuse a few lines.

## Dataclasses

- Use `@dataclass` for data-centric objects with declared fields and value-oriented behavior.
- Declare field types and defaults explicitly. Use `field(default_factory=...)` for mutable defaults such as lists, dictionaries, and sets.
- Use `frozen=True` when instances should be immutable and `slots=True` when supported and compatible with the project.
- Use `kw_only=True` for configuration or records with many fields when positional construction would be fragile.
- Use `__post_init__` only for local invariant checks or normalization that belongs to construction; keep complex workflows in regular functions or methods.
- Use `compare=False` or `repr=False` only when the field truly should not participate in that behavior, and document the domain reason in the design or test.
- Do not use a dataclass as a replacement for validation, a service object, or a database model when the project already has a suitable abstraction.
- Do not use mutable default expressions (`items: list[str] = []`) or expose mutable internals without a clear ownership rule.

## Typing and structure

- Annotate public function parameters and return values, especially at module and service boundaries.
- Use precise collections and domain types instead of `Any`. Use `Any` only when an external boundary genuinely cannot be described and isolate it there.
- Prefer `X | None` on supported Python versions and narrow optional values before use.
- Use `Protocol` for structural dependencies when it makes a function easy to test without coupling it to a concrete client.
- Keep imports explicit and avoid wildcard imports. Avoid circular dependencies by moving shared types to a small dependency-neutral module.
- Keep parsing, validation, persistence, and presentation separate so each can be tested independently.

## Testing with pytest

- Use pytest as the default test runner and write tests as plain functions named `test_*` in `tests/` files named `test_*.py`.
- Test observable behavior rather than implementation details or private method calls. Structure each test as arrange, act, and assert, with one primary behavior per test.
- Name tests by scenario and expected result, such as `test_import_rejects_missing_coordinates`.
- Use fixtures for reusable setup, injected dependencies, temporary paths, and cleanup. Keep fixtures small and choose the narrowest useful scope; do not hide important test inputs in large autouse fixtures.
- Use `@pytest.mark.parametrize` for equivalent input/output cases. Give parameters readable `ids` when the default case names are unclear, and keep distinct failure reasons in separate tests.
- Use `pytest.raises(ExpectedError, match="...")` to verify exception type and meaningful message. Do not use a bare `pytest.raises` when the wrong exception or message would indicate a bug.
- Use `tmp_path` for filesystem tests, `monkeypatch` for environment variables and narrowly scoped replacement of external boundaries, and `caplog` or `capsys` when logged or printed output is part of the contract.
- Mock network, database, clock, and other external systems at their boundary. Verify the contract that matters, but do not mock the unit's own logic or build mocks that merely reproduce the implementation.
- Cover the happy path, boundary values, malformed input, empty input, duplicate input, and expected exceptions where relevant. Assert exact domain results or important fields, not only truthiness or absence of errors.
- Keep tests deterministic: control time, randomness, filesystem paths, environment variables, and external clients explicitly. Add a regression test for every bug fix.
- Run a focused test after each local change, for example `uv run --project backend/app pytest backend/tests/test_load_to_mongo.py -q`, then run the complete suite with `pytest` before finishing. Use the repository's documented wrapper, such as `uv run pytest`, when one exists.

## Common antipatterns

- God functions or god classes that parse input, apply business rules, persist data, and format responses in one place.
- Boolean blindness: unexplained booleans passed positionally or returned without a clear contract.
- Mutable default arguments, shared mutable class attributes, and accidental mutation of caller-owned data.
- Broad exception handling that converts real failures into `None`, empty collections, or misleading success.
- Hidden global configuration, import-time side effects, and constructors that perform expensive I/O.
- Reimplementing standard-library behavior, duplicating validation in every caller, or adding abstractions before a repeated need exists.
- Pytest tests coupled to call order, private implementation details, exact incidental formatting, unverified mocks, or broad autouse fixtures.
- Overusing inheritance, enums, dataclasses, properties, or type abstractions where a function and a plain value would be clearer.

## Pattern examples

Prefer explicit domain names, narrow functions, immutable value objects, and behavior-focused pytest tests:

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WaterPoint:
	name: str
	latitude: float
	longitude: float


def is_in_bounds(latitude: float, longitude: float) -> bool:
	return -90 <= latitude <= 90 and -180 <= longitude <= 180
```

```python
import pytest


@pytest.mark.parametrize(
	("latitude", "longitude", "expected"),
	[
		(47.37, 8.54, True),
		(91.0, 8.54, False),
	],
	ids=["valid_coordinates", "latitude_out_of_range"],
)
def test_is_in_bounds(latitude, longitude, expected):
	assert is_in_bounds(latitude, longitude) is expected
```

Use fixtures for shared setup and `pytest.raises` for expected failures:

```python
@pytest.fixture
def valid_water_point():
	return WaterPoint(name="Station", latitude=47.37, longitude=8.54)


def test_point_has_domain_values(valid_water_point):
	assert valid_water_point.name == "Station"


def test_rejects_invalid_coordinates():
	with pytest.raises(ValueError, match="latitude"):
		create_water_point(name="Station", latitude=91.0, longitude=8.54)
```

## Antipattern examples

Avoid vague names, mutable defaults, hidden side effects, and tests that only prove that code was called:

```python
# Avoid: unclear names, mutable default, and mixed responsibilities.
def process(data=[], flag=False):
	data.append(load_from_database())
	if flag:
		save_to_database(data)
	return bool(data)
```

Prefer separate responsibilities and a safe default:

```python
def append_loaded_points(points: list[WaterPoint]) -> list[WaterPoint]:
	return [*points, *load_water_points()]


def should_save(points: list[WaterPoint], *, save: bool) -> bool:
	if save:
		save_water_points(points)
	return bool(points)
```

Avoid broad exception handling and weak pytest assertions:

```python
# Avoid: hides the defect and does not verify the result.
def load_point(path):
	try:
		return read_point(path)
	except Exception:
		return None


def test_load_point(monkeypatch):
	monkeypatch.setattr("module.read_point", lambda path: WaterPoint("Station", 47.37, 8.54))
	assert load_point("point.json")
```

Prefer explicit failure behavior and assertions on the important contract:

```python
def load_point(path: str) -> WaterPoint:
	try:
		return read_point(path)
	except FileNotFoundError as error:
		raise ValueError(f"point file not found: {path}") from error


def test_load_point_missing_file(tmp_path):
	with pytest.raises(ValueError, match="point file not found"):
		load_point(str(tmp_path / "missing.json"))
```

## Completion checklist

- Names communicate domain intent and follow the project's naming conventions.
- Functions and classes have one clear responsibility and explicit dependencies.
- Mutable state has a deliberate ownership and lifetime.
- Boundary validation and exception behavior are explicit.
- Pytest tests cover the changed behavior, edge cases, and regressions without over-mocking.
- The focused pytest selection passes, then the full available pytest suite and other project validation commands pass.
- The diff contains no unrelated refactoring or generated data.
