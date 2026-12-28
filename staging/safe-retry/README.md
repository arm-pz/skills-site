# safe-retry

An agent skill that checks whether a recurring job can run again without sending, charging or posting twice.

The hard case: your provider accepted the email, but the confirmation never came back. Should the job resend? It can't tell from the timeout, so it has to look. This skill runs your job against a local mock, loses the reply on purpose, and shows you what your client would have received.

    git clone https://github.com/skill-smith/safe-retry ~/.claude/skills/safe-retry

Try the worked example, no account or network needed:

    cd ~/.claude/skills/safe-retry/examples/weekly-update
    python ../../scripts/retry_check.py before.json   # 2 pass, 10 fail
    python ../../scripts/retry_check.py after.json    # 12 pass

Python 3.9+, standard library only. Your job can be in any language. It needs to read its provider URL and run date from environment variables.

It tests against a mock, so confirm the lookup and any idempotency key once in your provider's own test mode. It does not promise exactly-once delivery.

Prompted by Greg Isenberg's episode on AI agents, which suggests a receipt log that a scheduled job checks before it sends again. MIT licensed.
