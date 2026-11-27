# Website maintenance

2026-10-24: The owner explicitly authorized replacing personal LINE links on joyforest.tw, camp.8-ways.com and van.joyforest.tw with the official account `@281uducw`, using `https://line.me/R/ti/p/@281uducw`. LINE is the primary contact; retain smaller secondary WhatsApp, phone and email options.

This is a contact-link rollout only, not authorization to enable AI auto-replies, LINE Webhook, payments or automated booking. The owner requests suggested replies in Codex first and explicitly authorizes sending afterward.

Preserve the current published event content and assets. The 2026-10-19 production deployment was an ad-hoc upload newer than the former Git main. Its verified source is `/Users/joyforest/Documents/網站/joyforest-site-full/site/`. The 2026-10-24 reconciliation preserves that live content before changing contact links. Do not redeploy stale local source over it.

2026-11-27: The production deployment `858c7614-347a-4728-9ab1-924303ce6e5b` had reintroduced the personal LINE link in the global mobile CTA. Current production content was saved before repair. All contact entries must use `https://line.me/R/ti/p/@281uducw` and clearly say official LINE. Preserve phone links. Before publishing, scan page HTML, shared components, JavaScript and generators for the old personal LINE link and numeric LINE ID. The repaired local release is `/Users/joyforest/Documents/網站/joyforest-site-full/line-fix-20261127/`; the corresponding Git source is `/Users/joyforest/Documents/網站/joyforest-site-full/source-20261127/`. Publish from a committed source version so later uploads do not reintroduce stale contact links.
