# $title

<!-- Qué es esta placa y para qué sirve, en una o dos frases. -->

## Estado

<!-- hwd:begin phases -->
<!-- hwd:end -->

## Requisitos

<!-- hwd:begin requirements -->
<!-- hwd:end -->

## Dónde está cada cosa

Este repositorio es un [Hardware Dossier](https://github.com/mauro-hw/hardware-dossier) y se comprueba con `hwd`:

- `architecture/`: requisitos, bloques, puertos y contratos.
- `decisions/`: decisiones. `options/`: alternativas previstas en el diseño.
- `parts/`: fichas de piezas (origen del datasheet y los valores en los que se apoya el diseño).
- `dfm/`: capacidades del fabricante, de las que salen las reglas de diseño de KiCad.
- `measurements/`: sesiones de banco. `reviews/`: actas de revisión y bloqueos de fase.
- `cad/`: el proyecto KiCad. `docs/`: narrativa libre.
- `AGENTS.md`: qué puede y qué no puede hacer aquí un agente de IA.

Después de cambiar cualquier cosa: `hwd render` y luego `hwd check`.
