# Hermes Agent

### Plugins
```bash
# Force transparent background on Codex OAuth image backend
git cherry-pick \
  5f78a513f2109907925e7da626aa292ce13a1a83
```

### Rebuild TUI
```bash
bash -eo pipefail -c '
  cd ~/.hermes/hermes-agent
  source ./activate
  pnpm --dir ui-tui run build
  hermes gateway restart --detach
'
```

### [v1.0.4](./SPEC.v1.0.4.md)
```bash
git cherry-pick \
  1005ca07c59265b2562b5780a718d2653eb6736a \
  9296a556152820f166a2e4c6722bff61571b9702 \
  8613cc1524f32c641d7880a63f58c67b069a7949
```

### [v1.0.0](./SPEC.v1.0.0.md)
```bash
git cherry-pick \
  a5fe8a442ce0f239155be44ddc34ca022c71ea0b
```

### [v0.23.6](./SPEC.v0.23.6.md)
```bash
git cherry-pick \
  c7ab7b883d1c0eb9f856d0312aa53e073c1a81f8
```

### [v0.23.5](./SPEC.v0.23.5.md)
```bash
git cherry-pick \
  907befdfabde7dcf06fffac5e64dee64281febdb \
  cd395cf901f67b168f1368eb4830ef790113091c \
  8b325348c57f169d4b9074fdf0bb6abd1760467a
```

### [v0.23.3](./SPEC.v0.23.3.md)
```bash
git cherry-pick \
  5dcfa74a7a856e112d50a0e38a7feca45c521f77 \
  0cbb334891b6a565a6a492b19aa918bff25c3819
```
