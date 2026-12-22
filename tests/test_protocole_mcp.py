"""Point d'entrée du client MCP. Sans paquet, aucun succès n'est affiché."""

import importlib.util


def test() -> None:
    if importlib.util.find_spec("mcp") is None:
        print("MCP_PROTOCOLE_NON_EXECUTE")
        print("MCP_CLIENT_REEL_ABSENT")
        return
    from test_client_mcp_stdio import test as client_reel

    client_reel()


if __name__ == "__main__":
    test()
