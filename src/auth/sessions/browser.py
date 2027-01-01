"""Nome curto do navegador, para a pessoa reconhecer cada acesso."""

# A ordem importa: o Edge, o Opera e o Samsung também dizem Chrome, e quase todos dizem Safari
BROWSERS = (
    ("Edg", "Edge"),
    ("OPR/", "Opera"),
    ("SamsungBrowser/", "Samsung Internet"),
    ("Firefox/", "Firefox"),
    ("FxiOS/", "Firefox"),
    ("Chrome/", "Chrome"),
    ("CriOS/", "Chrome"),
    ("Safari/", "Safari"),
)
# O Android também diz Linux, e o iPhone também diz Mac
DEVICES = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("Windows", "Windows"),
    ("CrOS", "Chromebook"),
    ("Macintosh", "Mac"),
    ("Linux", "Linux"),
)


def first_match(agent: str, names: tuple[tuple[str, str], ...]) -> str | None:
    return next((name for mark, name in names if mark in agent), None)


def browser_name(agent: str) -> str:
    """Só nomes desta lista saem daqui. O texto que o navegador envia nunca é guardado."""
    browser = first_match(agent, BROWSERS)
    device = first_match(agent, DEVICES)
    if browser is None:
        return "Unknown browser"
    return f"{browser} on {device}" if device else browser
