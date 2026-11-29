# Synthetic Planning Specification

## Purpose and boundary

This document defines the fictional inputs and student-created rules for the academic planning simulation. It is not an aircraft maintenance program, operational procedure, or source of maintenance advice. The scheduler produces candidate slots only; a candidate is not an approval or a real-world recommendation.

The project will use original synthetic records authored for this assignment. Aircraft IDs, task names, utilization values, resources, and parts are fictional. No operational records or external maintenance requirements are used.

## Planning horizon and time

- The planning horizon is five consecutive fictional planning days, indexed `1` through `5`.
- Each day has two four-hour slots: `AM` and `PM`.
- Work is modeled only in whole slots. A task takes one or two consecutive slots on the same day.
- Projected aircraft utilization accrues once per day, after that day's candidate work slots. This is a simplifying simulation rule.
- Resource availability is stated per slot. A crew member and bay can each serve at most one task in a slot.

## Synthetic inputs

The scheduler input will contain:

- Aircraft records with a fictional ID, current utilization in hours, and projected utilization per planning day.
- Tasks with a fictional ID and aircraft ID, synthetic due-at utilization, earliest eligible day, duration in slots, required skill, required bay type, required parts, and prerequisite task IDs.
- Crew records with a fictional ID, skill, and available slots.
- Bay records with a fictional ID, bay type, and available slots.
- Parts inventory with fictional part IDs and available quantities.

IDs must be unique within their respective entity type, and every task reference must resolve to a supplied aircraft, resource type, part, or prerequisite. Missing or contradictory required input is reported explicitly; the scheduler does not invent a value.

## Due-status rules

For a task with due-at utilization `D`, aircraft current utilization `C`, and positive projected daily utilization `R`, compute remaining utilization as `D - C`:

- `PAST_DUE` when `D - C < 0`.
- `DUE_NOW` when `D - C = 0`.
- Otherwise, calculate `days_to_due = ceil((D - C) / R)`.
- `DUE_WITHIN_HORIZON` when `days_to_due <= 5`; otherwise `NOT_DUE_WITHIN_HORIZON`.

These are labels from the synthetic exercise only. A task with missing due inputs or non-positive projected utilization has no computed due status and is reported as requiring input review.

For candidate placement, the synthetic latest eligible day is `1` for `PAST_DUE` and `DUE_NOW` tasks, and `days_to_due` for tasks with positive remaining utilization. The effective window is from the task's `earliest_day` through the earlier of its synthetic latest eligible day and day `5`. A task with no overlap with this window is unassigned with an explicit due-window reason. Past-due or due-now status remains visible and requires human review; scheduling it does not resolve or approve that status.

## Resource and dependency constraints

A candidate assignment is valid only when all of the following hold:

1. The task is assigned wholly within its effective day window and its required consecutive slots are available on that day.
2. One crew member with the required skill and one bay with the required type are available for every slot occupied by the task.
3. No crew member or bay is assigned to more than one task in any slot.
4. Required parts are available in sufficient quantity. Inventory is decremented when a task is assigned, so tasks cannot consume the same unit twice.
5. Every prerequisite is assigned and completes on a strictly earlier planning day than its dependent task.
6. Every task is either assigned once or returned as unassigned with one or more machine-readable reasons. Nothing is silently dropped.

The scheduler will use a deterministic selection order: earliest effective latest day first, then task ID in ascending lexical order. For each task, it will select the earliest feasible day and slot sequence, then the lexically first eligible crew and bay IDs. If no feasible assignment exists, it will return the applicable conflict reasons rather than weakening a constraint.

## Output boundary

The scheduler output will contain candidate task assignments, selected resources and slots, computed synthetic due statuses, unassigned task IDs, and machine-readable reasons. It will not produce maintenance instructions, assess airworthiness, authorize deferrals, or approve dispatch or return to service. Language-model outputs may explain this result but may not create, remove, or reassign a candidate slot.

## Review and provenance

The student will review the rules and every expected golden-set output against this specification. Any later change to a rule will be recorded here and reflected in scheduler tests and affected expected outputs. Synthetic labels and results will not be described as operational ground truth.
