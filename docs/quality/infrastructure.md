# Infrastructure
- Measure traffic, saturation and p95 latency against a target. Consider horizontal scaling, stateless replicas and load balancing only for demonstrated demand.
- Consider a queue for heavy work. Test duplicate delivery, timeouts, worker failures and recovery. Use circuit breakers for cascading failures where warranted.
- Check redacted structured logs and trace correlation (e.g. OpenTelemetry) across service boundaries.
- Test automated backups by restoring data. Rehearse rollback and automate it only when safe for persistent state.
