# 3,020 visitors on launch day. None of them were people.

I relaunched a parked landing page. The next morning Cloudflare said 3.02k visitors, mostly from
Japan and South Korea.

I was thrilled. In my head there was already a market for Caffeinity in Japan. I was planning an
anime-themed post and a Q&A on Japan and coffee.

Then I looked at what they were asking for.

[image: Cloudflare analytics screenshot, paths visible]

## The paths

A one-page static site does not get a pile of 404s from real visitors. So I opened the paths:

- /.env
- /.git/config
- /wp-login.php
- /phpinfo.php
- assorted .ini config files

None of those ever existed on my site.

They were crawlers. Bots that sweep every new domain for whatever the deploy left behind:
environment files with API keys, Git metadata, PHP config, admin and debug pages. They don't care
what the site is. A new domain coming online is enough, and they arrive within a day.

## Why it didn't hurt, this time

Every one of those requests got a 404 or a 403. The site was static: no server code, no
database, no login.

So I was safe because there was nothing to find. Not because I had checked.

If it had been a server-rendered app with a .env sitting in the deploy folder, it would have been
a very different morning.

## How most sites ship now

It runs locally, so it goes to production. Especially if an agent wrote it, and especially if
you don't come from ops. Nobody asks what else went up with it.

The bots ask. Every time.

## So I made it a check

web-preflight is an agent skill for Claude Code, Codex and Cursor. Before you call a release
done, your agent asks your own site for the same things the bots ask for: a fixed list of 19
paths, including the .env variants, .git/HEAD and .git/config, package and composer files,
wp-admin, phpinfo and server-status.

Then it reads what actually came back, not just the status code. That was the lesson from my
logs:

- A 200 on /.env from a single-page app is usually the homepage served for every path, not your
  secrets. It tells those apart.
- A firewall blocking everything doesn't prove the site behind it is clean.
- Anything it could not actually request is INCONCLUSIVE. It never calls that a pass.

Verdict: PASS, PASS WITH FIXES, BLOCK or INCONCLUSIVE.

It's bounded on purpose: hard limits on requests and bytes, nothing sensitive written to disk,
and only for a site you own. It is not a scanner or a pen test.

[paste: real web-preflight summary block from a fresh deploy — do not post without it]

## The fans in Japan

They were my own projection. The anime post went up in steam.

What I got instead is a check I now run before every deploy. Run it before the bots get to your
site.

Install:
npx skills add arm-pz/web-preflight

Free, MIT. The rest of the set: github.com/arm-pz/caffeinity-skills

---

## Announcing post (no link)

> My landing page got 3,020 visitors on launch day.
>
> I started planning a Japan campaign.
>
> Then I read the paths they requested: /.env, /.git/config, /wp-login.php.
>
> None of them were people. Here's what every new site gets within 24 hours, and the check I
> run now before every deploy 👇

## First reply

> The skill: npx skills add arm-pz/web-preflight
> Works in Claude Code, Codex, Cursor. MIT.
> github.com/arm-pz/caffeinity-skills
