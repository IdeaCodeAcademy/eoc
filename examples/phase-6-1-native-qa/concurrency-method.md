# Independent concurrency checks

The runner is a separate Phase 6.1 QA artifact. It exercises the pinned Community ORM in an already isolated throwaway database and performs each asset operation as an ordinary Asset Register group member. Test setup uses synthetic companies, categories, and users. The script refuses databases outside its dedicated namespace.

Every scenario starts two independent Odoo cursors, verifies different PostgreSQL backend PIDs and transaction IDs, and captures each initial read before the first write. The first transaction flushes its change and stays open while the contender enters the ORM. The runner either observes the first backend in the contender's PostgreSQL blocker graph or observes the contender finish while the first transaction is still open. It verifies the final data in a fresh transaction.

- Simultaneous activation must have one successful write. Any lock conflict is handled explicitly, and a fresh retry must reject activation from Active.
- Simultaneous duplicate creation must leave one committed asset for the reference in the company. The same reference is then created successfully in a separate company.
- Competing activation and retirement must preserve the state machine. A rejected concurrent retirement can be retried in a fresh transaction after activation commits. A retired asset must reject reactivation.
- Two writes to distinct fields on the same asset must leave both intended values and preserve the company, reference, and state. A retryable transaction error is replayed explicitly using a new cursor.

The Phase 6.1 evidence distinguishes Odoo's immediate SKIP LOCKED rejection, PostgreSQL waits, serialization or unique errors, and explicit fresh retries. The test does not substitute sequential reproduction for the original overlapping operations. [Pinned Odoo database isolation](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py#L815-L823) · [Pinned Odoo row lock](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5066-L5092) · [PostgreSQL 16 transaction isolation](https://www.postgresql.org/docs/16/transaction-iso.html)
