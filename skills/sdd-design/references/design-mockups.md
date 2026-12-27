# Design mockups

Read from `skills/sdd-design/SKILL.md`, "Interview", before the first question about how something looks.

A mockup is a throwaway HTML page that shows the options of one design question. It is not product code. Run every `design-mockup` command from the consuming checkout. `<topic>` is a short name for this design in lowercase letters, digits, and hyphens; use the same one throughout.

## Offer once

When the first question about how something looks comes up in this design, ask whether to show mockups. Make it a question of its own and wait for the answer. Say that making mockups takes extra time and usage.

Ask this only once per design. If this conversation or its summary shows that you already asked, do not ask again; keep to the answer.

- Accepted: show a mockup with each later question about how something looks.
- Declined: make no mockup in this design. Continue in text.

If the human asks for a mockup, that is acceptance, even after declining. Do not ask again.

## Which questions

Use a mockup only for a question about how something looks: layout, what a screen contains, or a comparison of appearances. Ask every other question in text, even after the human accepted mockups and even when the feature has a screen. For example, ask "How many days should the data be kept?" in text.

## Author the mockup

1. Get the directory for drafts:

   ```text
   python3 <pack-root>/scripts/design-mockup prepare <topic>
   ```

2. Write one HTML file there. Put the options side by side or one after another, and label them A, B, and so on. Start with `<!DOCTYPE html>` and include `<meta charset="utf-8">` and a viewport `meta`. Keep the CSS in `<style>`. Use no script and no reference to another file or site; embed an image as inline SVG or a `data:` URL. Show a state such as an open menu as a separate picture.
3. Before showing it, run the check, and fix every problem it reports:

   ```text
   python3 <pack-root>/scripts/design-mockup check <file>
   ```

Do not change product code to make a mockup.

Then show it. When the environment variable `CLAUDE_CODE_REMOTE` is `true`, follow "Show it in a cloud session". Otherwise follow "Show it on the same computer".

## Show it on the same computer

1. Run this in the background (Claude Code: Bash with `run_in_background`), as a single command:

   ```text
   python3 <pack-root>/scripts/design-mockup start <topic>
   ```

2. Read `url` from the one line of JSON it prints, and put that URL in the chat.
3. For a revision, save the checked HTML in the same directory. The open page switches to the newest file by itself, at the same URL.

The server stops after 30 minutes in which nobody opened the page and no mockup was saved. If it has stopped, run `start` again and give the human the new URL.

## Show it in a cloud session

The human's browser cannot reach a server in this environment. Do not start the server, and do not give a `localhost` or `127.0.0.1` URL.

Show the same HTML file inside the app with the host's file display tool. On Claude Code, use `SendUserFile` with `display: "render"`. After a revision, show the file again.

The app may show only a file card and not open the mockup by itself. Each time, tell the human the file name and ask them to press that file in the conversation to open it. A tool result such as "delivered" does not mean that the human can see the mockup. If they say that pressing it does not show the mockup, follow "When it cannot be shown".

A description in text does not replace showing the mockup.

## Wait for the answer

In the same message, say briefly in text how the options differ. Then ask, and wait for the human to answer in the conversation.

Showing a mockup is not agreement. Neither is an opened page or no reply.

## When it cannot be shown

This covers a server that does not start, a human who says the URL does not open, and a display tool that is missing or fails.

Tell the human the reason, ask whether to continue in text, and wait for the answer. Do not switch to text silently.

## Keep the chosen mockup

Do this only when the human has approved saving the spec. Until then, write nothing in `docs/sdd/mockups/`.

1. Make an HTML file that contains only the chosen option, with the changes the human asked for. Before saving it, run `design-mockup check` on it.
2. Save it as `docs/sdd/mockups/<spec-stem>.html`, where `<spec-stem>` is the spec's file name without `.md`. For several screens, use `<spec-stem>-<screen>.html`.
3. Link to it from the spec with a relative path, such as `../mockups/<spec-stem>.html`, and commit it together with the spec.

Do not copy the comparison page or an option that was not chosen into `docs/`. They stay in `.sdd/mockups/`, outside Git.

For a bounded change, which has no spec, save the chosen mockup as `docs/sdd/mockups/<topic>.html` after the human approves the design, and commit it with the implementation.

## Finish

When the design ends, or is abandoned partway, stop the server if you started it:

```text
python3 <pack-root>/scripts/design-mockup stop <topic>
```
