# marketplace-core

Shared, marketplace-agnostic core for the [`vinted-sdk`](https://github.com/JakeGrievesVortexa/vinted-sdk)
and [`depop-sdk`](https://github.com/JakeGrievesVortexa/depop-sdk) Python clients.

It holds only the pieces both clients (and any downstream pipeline) need:

- **canonical models** — `Item`, `ItemDetail`, `UserProfile`, `Brand`,
  `SizeOption`, `Pagination`, `SearchResult` (`marketplace_core.types`),
- the **`Marketplace` protocol** and the `client_for()` registry
  (`marketplace_core.marketplace`),
- shared **exceptions** (`marketplace_core.exceptions`),
- a tiny SQLite **cache** (`marketplace_core.cache`),
- the Next.js **RSC "flight" parser** used by both SSR-based clients
  (`marketplace_core.flight`).

No third-party runtime dependencies.

## Install

```bash
pip install git+https://github.com/JakeGrievesVortexa/marketplace-core.git
```

## Usage

The core alone has no clients — install one (or both) SDKs to get a working
`client_for()`:

```bash
pip install \
  "marketplace-core @ git+https://github.com/JakeGrievesVortexa/marketplace-core.git" \
  "vinted-sdk @ git+https://github.com/JakeGrievesVortexa/vinted-sdk.git" \
  "depop-sdk @ git+https://github.com/JakeGrievesVortexa/depop-sdk.git"
```

```python
from marketplace_core import client_for

vinted = client_for("vinted", country="uk")
for item in vinted.search("issey miyake", price_to=150).items:
    print(item.price, item.title, item.url())

depop = client_for("depop", country="uk", headless=False)
print(depop.search("pleats please").items[:3])
depop.close()
```

Clients register themselves through the `marketplace.clients` **entry-point
group** — so `marketplace_core` never imports a specific marketplace (which
would be a circular import and would force every consumer to install every
client). You can also register your own:

```python
from marketplace_core import register_marketplace

register_marketplace("mysite", lambda **kw: MyClient(**kw))
```

Implementing a new marketplace only requires the `Marketplace` protocol in
`marketplace_core.types` and returning canonical models built with the
`Item.from_*` / `ItemDetail.from_*` / `UserProfile.from_*` constructors.

## License

MIT
