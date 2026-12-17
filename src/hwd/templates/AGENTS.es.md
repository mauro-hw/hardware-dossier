# AGENTS.md

Reglas para agentes de IA en este proyecto. Es un **Hardware Dossier** (`dossier.yaml`):
el diseño avanza por fases (arquitectura → esquemático → layout) y cada fase la cierra una persona.

## Siempre

- Después de cambiar cualquier cosa del dossier: `hwd render` y luego `hwd check`. No des un cambio
  por terminado con errores en `hwd check`.
- Cada número que propongas en un contrato lleva `origin: proposed` y su cuenta en `derivation`.
- Cada dato de un datasheet va a `parts/<MPN>.yaml` con página y condiciones. Si no lo has
  comprobado contra el PDF, `verified: false`.
- Para ver la arquitectura en KiCad, `hwd sheets` la dibuja como hoja raíz: una hoja por bloque, con
  sus puertos y redes. Cada bloque se dibuja dentro de su hoja.
- Decisiones con alternativas: `hwd new decision "Título"` (estado `proposed`). Medidas de banco:
  `hwd new measurement "Título" --id M1`.

## Nunca

- **No ejecutes `hwd approve`, `hwd sign`, `hwd people` ni `hwd key`**, ni edites `reviews/*.lock.yaml`,
  `reviews/*.authors.yaml` ni `people.yaml`: aprobar y firmar es cosa de personas.
- **No cambies el contrato de una fase aprobada** (requisitos, puertos, contratos, conexiones; y en el
  esquemático: piezas, valores, MPN, montaje y conexiones). Escribe la propuesta como decisión y
  pide que la apliquen y vuelvan a aprobar la fase. `hwd check` enseña la diferencia.
- **No edites el texto entre `<!-- hwd:begin … -->` y `<!-- hwd:end -->`** ni los ficheros con
  `# hwd:generated`: se regeneran. Cambia los datos de origen y ejecuta `hwd render`.

El hook de Claude Code (`hwd hook claude`, en `.claude/settings.json`) bloquea esas ediciones, y el CI
ejecuta `hwd check` en cada push.
