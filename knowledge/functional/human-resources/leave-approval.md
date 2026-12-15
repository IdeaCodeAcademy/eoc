---
{
  "id": "EOC-KB-HR-001",
  "title": "Employee leave request and approval",
  "category": "functional",
  "topic": "human-resources",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "hr_holidays",
    "hr_work_entry",
    "hr_calendar",
    "resource"
  ],
  "models": [
    "hr.leave",
    "hr.leave.allocation",
    "hr.work.entry.type",
    "hr.employee",
    "resource.calendar.leaves"
  ],
  "fields": [
    "hr.leave.state",
    "hr.leave.employee_id",
    "hr.leave.work_entry_type_id",
    "hr.leave.validation_type",
    "hr.leave.request_date_from",
    "hr.leave.request_date_to",
    "hr.work.entry.type.leave_validation_type",
    "hr.work.entry.type.requires_allocation",
    "hr.work.entry.type.request_unit"
  ],
  "methods": [
    "hr.leave.action_approve",
    "hr.leave.action_refuse",
    "hr.leave._action_validate",
    "hr.leave._check_approval_update",
    "hr.leave._validate_leave_request",
    "hr.leave._create_resource_leave"
  ],
  "related_rules": [
    "EOC-FUNC-001",
    "EOC-FUNC-003",
    "EOC-SEC-005",
    "EOC-TEST-002"
  ],
  "related_knowledge": [],
  "source_references": [
    {
      "id": "depends",
      "source": "odoo-community",
      "path": "addons/hr_holidays/__manifest__.py",
      "symbol": "depends",
      "lines": [
        24,
        29
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/__manifest__.py#L24-L29",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:b00fee34a1bc103879c455e6da27889ab512e47e0759f5369727430a8b77849c"
    },
    {
      "id": "type",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_work_entry_type.py",
      "symbol": "leave_validation_type / requires_allocation / request_unit",
      "lines": [
        67,
        94
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_work_entry_type.py#L67-L94",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:786fdf7bf1055313846ce45d5f1504b4060d81fb432540a54075800e7e7bf9d9"
    },
    {
      "id": "leave-state",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_leave.py",
      "symbol": "HrLeave.state / work_entry_type_id",
      "lines": [
        134,
        159
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L134-L159",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dd23c6da082f8dd207198d933a0dc012edc68708853b0cef6fd0b6a2e9470611"
    },
    {
      "id": "approval",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_leave.py",
      "symbol": "HrLeave.action_approve",
      "lines": [
        2203,
        2228
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2203-L2228",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dd23c6da082f8dd207198d933a0dc012edc68708853b0cef6fd0b6a2e9470611"
    },
    {
      "id": "permissions",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_leave.py",
      "symbol": "HrLeave._check_approval_update",
      "lines": [
        2604,
        2656
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2604-L2656",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dd23c6da082f8dd207198d933a0dc012edc68708853b0cef6fd0b6a2e9470611"
    },
    {
      "id": "access",
      "source": "odoo-community",
      "path": "addons/hr_holidays/security/ir.access.csv",
      "symbol": "hr_leave_rule_employee",
      "lines": [
        2,
        19
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/security/ir.access.csv#L2-L19",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:833c49a9aef5ee4d5005ed8103902250acd355c98e8253d1f45e8740a414824b"
    },
    {
      "id": "calendar",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_leave.py",
      "symbol": "HrLeave._validate_leave_request / _create_resource_leave",
      "lines": [
        2056,
        2110
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2056-L2110",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dd23c6da082f8dd207198d933a0dc012edc68708853b0cef6fd0b6a2e9470611"
    },
    {
      "id": "refuse",
      "source": "odoo-community",
      "path": "addons/hr_holidays/models/hr_leave.py",
      "symbol": "HrLeave._action_validate / action_refuse",
      "lines": [
        2368,
        2427
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2368-L2427",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dd23c6da082f8dd207198d933a0dc012edc68708853b0cef6fd0b6a2e9470611"
    }
  ],
  "keywords": [
    "time off",
    "employee leave",
    "leave approval",
    "allocation",
    "hr leave",
    "calendar leave",
    "double validation"
  ],
  "aliases": [
    "HR leave request",
    "ဝန်ထမ်း ခွင့်တောင်းခံချက်"
  ],
  "claims": [
    {
      "id": "time-type",
      "text": "The 20.0 Time Off model uses hr.work.entry.type for time type; its policy includes allocation requirements, day/half-day/hour requests, and no approval, HR, approver, or both approvers.",
      "status": "VERIFIED",
      "sources": [
        "type",
        "leave-state"
      ]
    },
    {
      "id": "approval-states",
      "text": "The normal waiting state is confirm. Depending on the actor and policy, action_approve progresses through validate1 or delegates to final validation. The officer path can validate in one step.",
      "status": "VERIFIED",
      "sources": [
        "leave-state",
        "approval",
        "permissions"
      ]
    },
    {
      "id": "calendar-impact",
      "text": "Final validation creates resource-calendar leave for applicable nonempty periods, and can create a calendar event if the time type enables it. Refusal changes the state and removes or disables associated calendar effects.",
      "status": "VERIFIED",
      "sources": [
        "calendar",
        "refuse"
      ]
    },
    {
      "id": "role-check",
      "text": "The approval transition check evaluates the configured Time Off Officer group and the employee's designated leave manager. Employee-level leave access is also scoped in the access declarations.",
      "status": "VERIFIED",
      "sources": [
        "permissions",
        "access"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Payroll and work-entry localization effects are outside this source-led leave workflow.",
    "Approver eligibility, calendar effects, allocations, and duration must be tested against the target work schedules and company settings."
  ]
}
---

# Employee leave request and approval

## Overview

Request employee time off, enforce an allocation and approval policy where configured, and update availability after validation. The public `hr_holidays` addon depends on `hr_work_entry`, `hr_calendar`, and `resource` at the pinned revision.

## Configuration and roles

Configure the time type (`hr.work.entry.type`), including required allocation, permitted duration unit, and approval policy. Use employee, designated time-off approver, and Time Off Officer or administrator roles as applicable. Verify the employee's company, schedule, and applicable allocations before testing.

## Business flow

1. An employee submits an `hr.leave` for the selected period and time type. The waiting state is `confirm` unless applicable workflow policy advances the request.
2. An authorized actor runs `action_approve()`. The first approval can set `validate1`; an authorized final validation reaches `validate`. The official path permits an officer to validate directly under the applicable checks.
3. Refusal uses `action_refuse()` and records `refuse`. Final validation applies calendar/resource leave effects. Cancellation or reset are separate transitions with their own eligibility.

## Accounting and inventory impact

The verified core effects are leave status and employee availability. Payroll, journals, work-entry generation outside this flow, and localization require separate module evidence. This flow does not represent a stock transaction.

## Extension points and edge cases

Inspect the time type and transition/access methods before adding a custom approval step. Preserve state authorization and calendar effects. Check insufficient allocation, overlaps, public holidays, time zones, and privacy when exposing employee absences.

## Testing strategy

Submit full-day, half-day, and hourly synthetic requests where configured. Run employee, approver, officer, and unauthorized-user cases. Cover two-step validation, refusal of an approved request, insufficient allocation, and a daylight-saving boundary on a test calendar.

## Edition and customization scope

The entry describes standard Community Time Off. Enterprise-only payroll and OCA or project-specific leave rules require independent evidence. Project settings and runtime validation remain unknown.

## Related engineering rules

`EOC-FUNC-001`, `EOC-FUNC-003`, `EOC-SEC-005`, `EOC-TEST-002`.

## Source evidence

- **depends** — [`depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/__manifest__.py#L24-L29)
- **type** — [`leave_validation_type / requires_allocation / request_unit`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_work_entry_type.py#L67-L94)
- **leave-state** — [`HrLeave.state / work_entry_type_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L134-L159)
- **approval** — [`HrLeave.action_approve`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2203-L2228)
- **permissions** — [`HrLeave._check_approval_update`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2604-L2656)
- **access** — [`hr_leave_rule_employee`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/security/ir.access.csv#L2-L19)
- **calendar** — [`HrLeave._validate_leave_request / _create_resource_leave`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2056-L2110)
- **refuse** — [`HrLeave._action_validate / action_refuse`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_holidays/models/hr_leave.py#L2368-L2427)
