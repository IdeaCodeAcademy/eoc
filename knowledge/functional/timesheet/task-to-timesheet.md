---
{
  "id": "EOC-KB-PROJ-001",
  "title": "Project task to timesheet",
  "category": "functional",
  "topic": "timesheet",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "project",
    "hr_timesheet",
    "hr",
    "analytic",
    "uom",
    "sale_timesheet"
  ],
  "models": [
    "project.project",
    "project.task",
    "account.analytic.line",
    "account.analytic.account",
    "hr.employee"
  ],
  "fields": [
    "project.project.allow_timesheets",
    "project.project.account_id",
    "project.task.stage_id",
    "project.task.state",
    "project.task.allow_timesheets",
    "project.task.timesheet_ids",
    "project.task.effective_hours",
    "account.analytic.line.task_id",
    "account.analytic.line.project_id",
    "account.analytic.line.employee_id",
    "account.analytic.line.unit_amount",
    "account.analytic.line.amount"
  ],
  "methods": [
    "project.task._compute_allow_timesheets",
    "project.task._compute_effective_hours",
    "account.analytic.line.create",
    "account.analytic.line._timesheet_postprocess_values"
  ],
  "related_rules": [
    "EOC-ODO-005",
    "EOC-FUNC-001",
    "EOC-SEC-002",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-SALES-001"
  ],
  "source_references": [
    {
      "id": "addons",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/__manifest__.py",
      "symbol": "depends",
      "lines": [
        18,
        24
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/__manifest__.py#L18-L24",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:767d3e3e88a4b02415cdac07ad6c2b42528198a986cd58aab685ca1be38f957b"
    },
    {
      "id": "project",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/project_project.py",
      "symbol": "ProjectProject.allow_timesheets / _compute_allow_timesheets",
      "lines": [
        11,
        52
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_project.py#L11-L52",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:f67ff8250e68070a8e2addb933359988832710256bf751d4cffa6a7d8165d4bd"
    },
    {
      "id": "task",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/project_task.py",
      "symbol": "ProjectTask.timesheet_ids / effective_hours",
      "lines": [
        38,
        52
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L38-L52",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:470ff3be393109efe68a8683d16c132903535371e2799e5808aeaf01b548ff37"
    },
    {
      "id": "task-state",
      "source": "odoo-community",
      "path": "addons/project/models/project_task.py",
      "symbol": "ProjectTask.stage_id / state",
      "lines": [
        161,
        175
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/project/models/project_task.py#L161-L175",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:697da14be5c0f442fb27c01d8fffcb220ee06df3fe6bcf717fc2e4d965fe11b5"
    },
    {
      "id": "enabled",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/project_task.py",
      "symbol": "ProjectTask._compute_allow_timesheets",
      "lines": [
        81,
        84
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L81-L84",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:470ff3be393109efe68a8683d16c132903535371e2799e5808aeaf01b548ff37"
    },
    {
      "id": "hours",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/project_task.py",
      "symbol": "ProjectTask._compute_effective_hours",
      "lines": [
        100,
        112
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L100-L112",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:470ff3be393109efe68a8683d16c132903535371e2799e5808aeaf01b548ff37"
    },
    {
      "id": "entry",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/account_analytic_line.py",
      "symbol": "AccountAnalyticLine.task_id / project_id / employee_id",
      "lines": [
        59,
        76
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L59-L76",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:cead09e2daf9b9daec51a52fd16ef83a6c369327575eb1f9519985da2b0cefb5"
    },
    {
      "id": "employee",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/account_analytic_line.py",
      "symbol": "AccountAnalyticLine.create",
      "lines": [
        304,
        330
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L304-L330",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:cead09e2daf9b9daec51a52fd16ef83a6c369327575eb1f9519985da2b0cefb5"
    },
    {
      "id": "cost",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/models/account_analytic_line.py",
      "symbol": "AccountAnalyticLine._timesheet_postprocess_values",
      "lines": [
        457,
        486
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L457-L486",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:cead09e2daf9b9daec51a52fd16ef83a6c369327575eb1f9519985da2b0cefb5"
    },
    {
      "id": "view",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/views/project_task_views.xml",
      "symbol": "timesheets_tab",
      "lines": [
        43,
        56
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/views/project_task_views.xml#L43-L56",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:790f919fe2815700d31459fe78d46ec361576e28f1efe77ac02a46e4b6b77657"
    },
    {
      "id": "roles",
      "source": "odoo-community",
      "path": "addons/hr_timesheet/security/ir.access.csv",
      "symbol": "timesheet_line_rule_user / timesheet_line_rule_approver",
      "lines": [
        2,
        21
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/security/ir.access.csv#L2-L21",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:102f2f21a51ab6ac6eeb67010f5b939167a7c6d2124b66ca0c5b171b1e42a372"
    },
    {
      "id": "sales",
      "source": "odoo-community",
      "path": "addons/sale_timesheet/__manifest__.py",
      "symbol": "depends",
      "lines": [
        9,
        16
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_timesheet/__manifest__.py#L9-L16",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:68790a18183d0d933e041234f056444316ec4c6ab6fffce475d8b606f0df151f"
    }
  ],
  "keywords": [
    "timesheet",
    "project task",
    "time entry",
    "analytic cost",
    "effective hours",
    "employee time tracking"
  ],
  "aliases": [
    "log time to project task",
    "ပရောဂျက် အလုပ်ချိန်မှတ်တမ်း"
  ],
  "claims": [
    {
      "id": "task-link",
      "text": "The project and task link to timesheets through account.analytic.line. The task's Timesheets page depends on project settings, analytic account and group-related conditions.",
      "status": "VERIFIED",
      "sources": [
        "project",
        "task",
        "enabled",
        "entry",
        "view"
      ]
    },
    {
      "id": "time-spent",
      "text": "For persisted tasks the effective-hours computation groups analytic lines by task and sums unit_amount.",
      "status": "VERIFIED",
      "sources": [
        "hours"
      ]
    },
    {
      "id": "cost",
      "text": "Timesheet processing checks active analytic accounts and consistent company associations. Timesheet amount can reflect employee cost multiplied by entered time and converted to account currency.",
      "status": "VERIFIED",
      "sources": [
        "employee",
        "cost"
      ]
    },
    {
      "id": "security",
      "text": "The access declarations distinguish a user's own permitted project timesheets, approver access, and manager access.",
      "status": "VERIFIED",
      "sources": [
        "roles"
      ]
    },
    {
      "id": "optional-bridge",
      "text": "The public sale_timesheet bridge depends on sale_project and hr_timesheet and supports delivered sales quantities based on time entries.",
      "status": "VERIFIED",
      "sources": [
        "sales"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Time approval, billing, payroll, and timer behavior beyond the verified core entry flow depend on separately verified addons and configuration.",
    "Task-stage transitions and timesheet access were inspected in source and have not been executed."
  ]
}
---

# Project task to timesheet

## Overview

Track time spent on a task for project progress and analytic costing. The public `hr_timesheet` addon depends on `hr`, `analytic`, `project`, and `uom`. A timesheet is an analytic line tied to the task or project and the employee.

## Configuration and roles

Enable timesheets for the project, supply the analytic account, and verify company and employee setup. The project's privacy and allowed users affect access. Verify Timesheet User, Approver, and Manager access declarations for the intended roles.

## Business flow

1. Create or open a project task with timesheets enabled and an active project analytic account.
2. Enter a date, employee, description, and time on the task's **Timesheets** page, or use the corresponding timesheet entry with the task selected. The saved analytic line carries `project_id`, `task_id`, `employee_id`, and `unit_amount`.
3. The task aggregates stored entries into `effective_hours`. Task stage and task state are distinct fields. Logging time updates the metrics used by the task rather than serving as a task approval action.

## Accounting and inventory impact

The analytic amount can carry the employee cost of time in analytic accounting. It is not the same event as posting a general-ledger invoice. Billing based on delivered hours uses the separate `sale_timesheet` bridge and the applicable sales configuration. The core time entry has no stock movement.

## Extension points and edge cases

Inspect `_timesheet_postprocess_values()` and task time aggregation before altering cost or summaries. Preserve time units, employee company, and analytic account isolation. Review inactive accounts, private projects, task changes, and employee access.

## Testing strategy

Record two entries totaling three hours on one synthetic task and check the analytic records and task total. Change one entry and verify the recomputation. Test an inactive analytic account, the wrong company, and two users with different project permissions before enabling any billing bridge.

## Edition and customization scope

Standard Community time entry and the named public bridge are supported by the pinned source. Enterprise approvals or timers, OCA extensions, and private automation remain unverified.

## Related engineering rules

`EOC-ODO-005`, `EOC-FUNC-001`, `EOC-SEC-002`, `EOC-TEST-002`.

## Source evidence

- **addons** — [`depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/__manifest__.py#L18-L24)
- **project** — [`ProjectProject.allow_timesheets / _compute_allow_timesheets`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_project.py#L11-L52)
- **task** — [`ProjectTask.timesheet_ids / effective_hours`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L38-L52)
- **task-state** — [`ProjectTask.stage_id / state`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/project/models/project_task.py#L161-L175)
- **enabled** — [`ProjectTask._compute_allow_timesheets`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L81-L84)
- **hours** — [`ProjectTask._compute_effective_hours`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/project_task.py#L100-L112)
- **entry** — [`AccountAnalyticLine.task_id / project_id / employee_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L59-L76)
- **employee** — [`AccountAnalyticLine.create`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L304-L330)
- **cost** — [`AccountAnalyticLine._timesheet_postprocess_values`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/models/account_analytic_line.py#L457-L486)
- **view** — [`timesheets_tab`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/views/project_task_views.xml#L43-L56)
- **roles** — [`timesheet_line_rule_user / timesheet_line_rule_approver`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/hr_timesheet/security/ir.access.csv#L2-L21)
- **sales** — [`depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_timesheet/__manifest__.py#L9-L16)
