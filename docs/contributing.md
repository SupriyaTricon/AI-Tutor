# Contributing

This document mirrors the standards in the root `README.md`. Keep both in sync.

## Workflow

1. Pull the latest `main`.
2. Create a branch: `feat/m1-your-feature`.
3. Make your changes. Run `make check` (lint + typecheck) before committing.
4. Push and open a PR. Title must follow Conventional Commits format.
5. At least one team member reviews and approves.
6. Squash merge.

## Module ownership

If you are modifying another engineer's module, loop them in on the PR even if you only need one reviewer.

## Updating a module README

Any change to a module's public interface (schemas, function signatures, behaviour) requires updating that module's `README.md` in the same PR.
