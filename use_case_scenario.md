# Use-Case Anchor: Scheduled Aircraft Maintenance Planning Support

## Workplace context and users

I am a software developer with experience in aircraft-maintenance software. In
my aerospace organization, similar software-supported scheduled-maintenance
planning and report-generation activities are part of the existing work
environment. Internal maintenance engineers are the intended users. Reports are
reviewed through multiple levels of internal meetings before relevant
documentation proceeds through the organization's FAA-related certification
process.

This is a description of my professional context, not a hypothetical
organizational workflow. To protect confidentiality, I have omitted the
employer and system names, meeting titles, internal data, and detailed approval
criteria. The Part B project is a separate academic prototype that models
selected aspects of this workflow using synthetic data; it is not the
organization's production application and is not used in its approval process.

### Current-state baseline (qualitative, experience-based)

The current organizational context is software-supported scheduled-maintenance
planning and report generation for internal maintenance engineers, followed by
multiple levels of internal meeting review before relevant documentation moves
through the FAA-related process. This is the qualitative baseline for the
assignment's use case. No organization-specific preparation-time, rework,
first-review completeness, or on-time completion figures are included or
claimed; those values are confidential or have not been measured for this
academic prototype.

## Problem and proposed value

Scheduled maintenance planning brings together aircraft utilization, task due
windows, work duration, planning slots, and constraints such as qualified staff,
maintenance bays, and parts. The Part B prototype demonstrates a small,
synthetic-data version of software support for organizing this information into
a draft plan and handover, highlighting candidate work, unassigned tasks,
resource conflicts, and missing information for engineer review. Supporting
on-time scheduled maintenance is the real-world business objective. This
academic prototype has not been deployed in the organization, and its effect on
on-time maintenance or review effort has not been measured.

If the organization later authorizes an evaluation, useful baseline measures
could include median time to prepare a review-ready package, the number of
clarification or rework cycles, the proportion of packages complete at first
review, independently checked conflict-detection recall, and due-window
adherence. Those measures would need comparable operational data and an agreed
measurement period; model schema-validity scores are not substitutes for them.

### Illustrative scenario assumptions (not company evidence)

To make the classroom scenario concrete, assume one engineer prepares a
seven-day planning package covering eight synthetic scheduled tasks. For this
fictional example only, assume manual consolidation takes 90 minutes per package
and reviewers request two clarification rounds. A future, authorized pilot
might test a target of reducing median preparation time to 75 minutes or less,
while preserving every deterministic task assignment and identifying all
seeded critical conflicts. The package size, times, clarification rounds, and
target are invented assumptions: they are not measured company data, a claim
about the department's current process, or results produced by this prototype.

### Proposed measurement plan

Before any organizational pilot, obtain process-owner and safety/compliance
approval and agree on definitions and data handling. A proposed initial study
could compare 20 matched planning packages prepared under the existing process
and in a human-reviewed shadow workflow, subject to approval of the sample size.
Record active engineer preparation time (excluding waiting), clarification
rounds, and first-review completeness (required fields accepted without
data-related clarification). Have an independent qualified reviewer establish
the reference list for critical conflicts and calculate conflict-detection
recall. Track on-time completion within the approved due window as a contextual
operational outcome, not as an effect attributable to the language model alone.
Report medians and rates with the sample size and limitations; do not deploy
outputs operationally or use them to approve maintenance.

## Proposed workflow and system boundary

1. In a real deployment, approved company systems and procedures would remain the
   source of maintenance requirements and operational facts. This prototype uses
   only fictional aircraft identifiers and synthetic planning data.
2. Deterministic scheduling code checks only the explicit synthetic due windows
   and resource constraints and returns candidate slots, unassigned tasks, and
   conflict reasons.
3. A language model can organize supplied information into a structured review
   or handover draft, explain supplied results, and flag missing or conflicting
   inputs. It cannot change the scheduler's assignments or invent maintenance
   requirements.
4. In my organization, maintenance-related reports go through multiple levels of
   internal meeting review before relevant documentation proceeds through the
   established FAA-related process. This assignment is informed by that real
   workflow; its prototype does not implement or replace the organization's
   software or reviews, and authorized personnel retain all approval
   responsibilities.
5. If a particular work package requires external regulatory or certification
   documentation, it remains a downstream process governed by the organization's
   approved procedures and authorized personnel. The prototype does not submit
   documents to the FAA or make certification or airworthiness decisions.

## Data and safety limits

The project contains no real aircraft identifiers, maintenance records,
utilization records, restricted manuals, company procedures, or personnel data.
Its student-authored tasks and rules are synthetic examples, not approved
maintenance-program data or instructions. The prototype is not connected to
company systems and is not for operational use. Any future operational use would
require separate organizational authorization, approved data and procedures,
independent validation, qualified human oversight, and applicable regulatory
review. It does not approve maintenance, authorize deferrals, or authorize return
to service.
