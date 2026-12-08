# Sector: prototype

The pages a session draws for its human to look at. Read when work touches
`skills/prototype/` or the "Prototypes" section of `skills/brainstorming/SKILL.md`.

## Rulings

- A visual is a prototype page opened as a file on the machine the session runs on. pitcall
  serves nothing, and a page collects no answers: every question is asked in the terminal.
  "1A", "3B", "for 3 i think removing the server also". (#115)
- Pages are copied from the skill's starter templates and edited, never retyped, and a
  project's look lives in one `theme.css`: templates and pages take colours, font and
  corner radius only from it. A test holds the templates to that and to a size limit. (#115)
- Drafts are scratch under `.pitcall/prototype/`. The pages a spec rests on are committed
  under `prototype/` on the work's branch and land with it; nothing is written there in a
  checkout of the default branch. "7A". (#115)
- `prototype/` is a fixed folder with no config key: "its under prototype/", "5A". (#115)
- The name is the owner's own word: "how about we add prototype ui ux? as a command?" (#115)
- OpenUI is not adopted for pitcall's visuals: they stay pages written by hand from the
  templates. "1A". (#107)

## How it is built

- `skills/prototype/SKILL.md`: when to draw, the steps, and how pages are kept.
- `skills/prototype/templates/`: `theme.css`, `page.html`, `app-shell.html` and
  `components.html`. Each page loads Tailwind's browser build from its CDN and links
  `theme.css`.
