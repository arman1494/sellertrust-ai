# Engineering decisions

- Use the stable Python MCP SDK v1 API and actual in-memory streams for private services. This avoids launching four processes with database access. A separate stdio facade supports client integration.
- Keep currency in integer cents and use decimal rounding for display metrics. Store reproducible dates relative to a fixed snapshot.
- Choose a small normalized term-vector index in SQLite. A linear scan is inspectable at this corpus size. Do not mix vectors from different embedding spaces.
- Use PySide6 Essentials for the widgets and run asyncio outside the GUI thread.
- Defer arbitrary command launchers and embedded agents. The gateway cannot contain code with the same OS privileges.
