"""Nada e apagado direto: vai para dados/lixeira/<data>/ (no servidor nao existe lixeira do sistema)."""
import shutil, time
from pathlib import Path
import comum

def enviar(caminho):
    p = Path(caminho)
    if not p.exists():
        return None
    dest = comum.LIXEIRA / time.strftime("%Y%m%d-%H%M%S") / f"{p.parent.name}-{p.name}"
    n = 2
    while dest.exists():                       # nunca sobrescreve nada na Lixeira
        dest = dest.with_name(f"{p.parent.name}-{p.name}-{n}"); n += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dest))
    return dest

def esvaziar_antigos(dias=30):
    """Unica funcao que apaga de verdade, e so da lixeira, so itens com mais de N dias."""
    limite = time.time() - dias * 86400
    if comum.LIXEIRA.exists():
        for d in comum.LIXEIRA.iterdir():
            if d.stat().st_mtime < limite:
                shutil.rmtree(d, ignore_errors=True)
