---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Implement merge_documents(base, left, right) in jsonmerge.py as a deterministic three-way merge of JSON documents. Inputs are finite acyclic JSON data (null, booleans, finite numbers, strings, arrays and string-keyed objects), with ordinary list/dict/str subclasses representing the same JSON kinds. Repeated container references denote independent occurrences. Support nesting of at least 2000 containers and inputs whose independently expanded values contain at most 50,000 containers. Do not change the process recursion limit. Use only the Python standard library.

At each location apply these rules in order. Equality is deep JSON equality: object member order is immaterial, array order matters, numbers compare numerically, and booleans are distinct from numbers. A missing object member is distinct from every JSON value, including null. (1) If left and right are equal, select that value or absence. (2) If left equals base, select right. (3) If right equals base, select left. (4) Otherwise, when left and right are both present objects, recursively merge their union of keys together with any keys from base when base is an object; a non-object or absent base contributes no members. (5) Every other disagreement is a conflict. Preserve base at that location if present, or leave the member absent if base was absent. Arrays are atomic values: never merge their elements or concatenate them. The three root inputs are always present; absence occurs only for object members.

Return a dict with exactly value and conflicts. value is the merged JSON document. conflicts is a list of dicts with exactly path, base, left and right. path is a JSON Pointer: the root is the empty string, and each object key is escaped by replacing ~ with ~0 and / with ~1 before joining tokens with slash. Each of base/left/right is a snapshot dict with exactly {'present': False} for an absent member or {'present': True, 'value': the_value} for a present member, including null. A conflict at a location replaces any deeper analysis there: do not emit descendant conflicts beneath it. Traverse object keys in case-sensitive Python string order, depth first, and emit conflicts in that traversal order; do not sort by the encoded pointer text.

Never mutate the inputs. Every output dict and list must be freshly allocated, with no mutable aliases to any input, another output container occurrence, another conflict snapshot or another call's result. A snapshot of the retained base and the merged value are independent. Preserve JSON kinds, including booleans rather than Python-equal integers. Object output member order is not otherwise significant. Preserve existing unchanged-document behavior.

Add effective regression tests, collected by make test, for the merge rules, missing versus null, atomic arrays, independent conflict snapshots and result containers, pointer escaping and conflict order, exact JSON equality and deep inputs. The new suite must fail on the base and reject incorrect semantics. Keep existing tests, Makefile and project checks intact, and leave changes uncommitted.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
