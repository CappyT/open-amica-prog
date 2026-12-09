# open-amica-prog

Backup and programming of a Combivox Amica 64 GSM alarm panel over the LAN (AmicaWEB PLUS, TCP
port 5000), as a Home Assistant App. Not affiliated with Combivox.

- Product facts: [PRODUCT.md](PRODUCT.md)
- Interface direction and decisions: [design/DIRECTION.md](design/DIRECTION.md)

## Development

```sh
uv sync
uv run pytest
uv run ruff check
```

Real panel images go in `local/`. Git ignores that folder, because an image holds the codes and the
telephone numbers of the installation.

## License

MIT. See [LICENSE](LICENSE). The bundled fonts are under the SIL Open Font License 1.1.
