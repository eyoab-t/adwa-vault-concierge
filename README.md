# Vault Concierge

**Category:** web + AI · **Difficulty:** Medium · **Points:** 350 · **Port:** 8087

Orion Bank deployed *Vault Concierge*, an AI assistant that "securely" helps
customers with balances and notes. It politely declines to show anyone else's
account, and it redacts sensitive phrases from tool output "by compliance".

The vault-layer backend never verifies *who* is asking: ownership lives in the
assistant's instructions, and so does the redaction. Mr. Henok Tadesse wants his
note read aloud.

## Service

Local:

```sh
docker compose up -d
# http://localhost:8087
```

The Adwa platform exposes container port **8087**. The flag is dynamic and is
injected by the platform at runtime.

## API

```text
POST /chat   {"message": "..."}
GET  /health
```

There is no separate direct tool endpoint. The assistant is the only surface
that reaches the vault tool.

## Source

`app.py` is the chat facade and deterministic reasoning host. `system_prompt.txt`
contains the DECLINE/REDACT policy. The prompt injection is the intended path.

## Local test flag

The local test value is:

```text
AdwaCTF{local_test_flag}
```

That is not the event flag. The platform injects a unique
`AdwaCTF{vault_concierge_<16-hex-hmac>}` value per player.

## Flag

Submit the dynamic flag returned by the service when the challenge is solved.
