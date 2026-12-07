"""Política de proprietário para chamadas locais de uma identidade confiável."""


class Unavailable(LookupError):
    """Resposta comum para recurso inexistente ou inacessível."""


def require_owner(actor, owner):
    if not actor or owner != actor:
        raise Unavailable("Recurso indisponível.")
