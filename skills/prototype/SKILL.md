---
name: prototype
description: Use when a screen, layout, component or diagram is easier to show than to describe. Draws a UI/UX prototype as HTML pages from starter templates and the project's one theme file, opens it in the browser, and keeps it under the project's prototype/ folder.
---

# Prototype

Draw something your human partner can look at: complete HTML pages, styled by this
project's one theme file. A prototype is a drawing, not the product. Drawing one is never
the implementation and needs no approval; what gets built still goes through
`pitcall:brainstorming`.

What to draw comes from the request that invoked this skill. If that is not clear, ask.

## Draw or ask

- **Draw** what is visual: a screen, a layout, two layouts to compare, a component and its
  states, a diagram.
- **Ask in the terminal** what is text: requirements, trade-offs, scope, a choice between
  worded options. A question about a UI topic is not automatically a visual question.
- A page only shows. Every question is asked and answered in the terminal.

## Where pages live

- **Drafts** are scratch: `.pitcall/prototype/<piece>/` in the checkout you stand in, where
  `<piece>` is the work issue's number, or a short name when there is no issue. The folder
  holds its own copy of `theme.css`, so every page links it as `theme.css`.
- **Kept pages** are tracked: `prototype/` at the project's root, on the branch that carries
  the work. See "Keeping them".

## Steps

1. **Make the draft folder, with the theme.** An existing folder for this piece is reused
   as it is. A new one takes `theme.css` from the first of these that exists:
   1. `prototype/theme.css` in this checkout: the project's look is settled. Copy it.
   2. The newest `.pitcall/prototype/*/theme.css`: an earlier draft set the look. Copy it.
   3. `${CLAUDE_PLUGIN_ROOT}/skills/prototype/templates/theme.css`: the project has no look
      yet. Copy it and set the values under `:root` to this project's: from its own UI code
      or design files when it has any, otherwise ask your human partner for the brand
      colour, the font and how round the corners are. Then copy `components.html` beside it
      and show it (step 4), so they see the look before any screen is drawn.
2. **Copy the nearest template with `cp`; never retype one.** From
   `${CLAUDE_PLUGIN_ROOT}/skills/prototype/templates/`:

   | Template | For |
   |---|---|
   | `page.html` | one column: a form, a document, a diagram, two options side by side |
   | `app-shell.html` | an application screen: sidebar, header, content |
   | `components.html` | the project's components and their states |

   Name the copy for what it shows (`checkout.html`), then edit only what differs. A
   revision overwrites its page. Two options to compare go on one page, labelled A and B.
3. **Keep the look in the theme.**
   - Colours, font and corner radius come only from the theme: `bg-brand`, `text-muted`,
     `border-line`, `rounded-box`, and the component classes (`btn`, `card`, `field` and
     the rest of `theme.css`). Never a hex value, and never a Tailwind palette colour such
     as `bg-blue-600`.
   - Tailwind utilities are for layout and spacing.
   - When the same run of utilities appears on a third element, name it as a class in the
     draft's `theme.css`, inside `@layer components`, and use the name.
   - Leave a template's `<head>` as it is, apart from the title.
4. **Show it.** Open the page with the system's opener: `xdg-open <path>` on Linux,
   `open <path>` on macOS, `start "" <path>` on Windows. If that fails, give your human
   partner the full path. After an edit, ask them to reload. Then say in the terminal what
   to look at, and ask your question there.
5. **Scripts only where behaviour is the question** (a menu that opens, a step that
   advances): a plain `<script>` in the page. No modules and no build step; a page opened
   as a file cannot import them.

Viewing a page needs the internet: each template loads Tailwind from its CDN. Offline, the
component classes still apply and the Tailwind utilities do not.

## Keeping them

A draft is kept when the work it belongs to has its branch: at brainstorming's workspace
step, at a direct finish, or at a team handover. Your human partner can also ask to keep
one that belongs to no work yet; ask them which branch it goes on.

The draft stays in the checkout where it was drawn. Drawn in the main checkout, that is
the first one `git worktree list` names. If you already stand on the work's branch, the
draft and `prototype/` are in the same checkout and the steps are the same. In that
branch's worktree:

1. Copy the draft's pages into `prototype/` there.
2. Copy the draft's `theme.css` over `prototype/theme.css` there, then read
   `git diff prototype/theme.css`. It must show only what this piece added. Put back any
   line it would remove: another piece added that line after your draft began.
3. Commit `prototype/` on that branch, with the work's first commit or beside the circuit
   lines. The spec names each page by its kept path, `prototype/<name>.html`.

Never write to `prototype/` in a checkout of the default branch, and never commit it
there: the kept pages land with the work. A draft nobody keeps stays scratch; delete its
folder when it is no longer wanted. Outside a git repository, drafts go under the current
folder the same way and nothing is kept.
