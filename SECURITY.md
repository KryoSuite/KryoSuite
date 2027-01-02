# Security

## Which versions get repairs

Only the newest release. Please update from 0.2.16 or older: those versions could contact another computer before asking when the AI read a specially made text or page.

## Report a security problem

Please **don't open a public issue**. Use **Security > Report a vulnerability** on this page. If that isn't there, open an issue that only says you found a security problem, without the details.

Say which version you have, what you did and what happened. Leave out private data. We confirm the report, repair it and name it in the changelog. We are a very small team, so we don't promise a fixed time.

## Good to know

- KryoSuite's server only listens on this PC (127.0.0.1).
- An AI model can be fooled by text it reads. KryoSuite marks such text as information and asks before steps that change something. With **Full control** on it doesn't ask.
- "Blocked folders" are not complete protection yet. Don't rely on them for private things.
- The releases aren't signed yet. Compare the checksum in `SHA256SUMS.txt`.
