# HyperVideo

**Video editing with Claude, from raw footage to an editable CapCut desktop project (Windows and Mac).** A plugin for [Claude Code](https://claude.com/claude-code).

[Português](README.md)

Drop your footage in a folder and ask Claude to *"edit this video"*. Claude:

1. **Sets up your computer.** It installs what's missing (ffmpeg, Node, [HyperFrames](https://hyperframes.heygen.com), real-sound skills, transcription) and always asks first.
2. **Organizes the project.** It suggests `BRUTOS` (footage), `REFERÊNCIAS VISUAIS` (references) and `IDENTIDADE VISUAL` (brand) folders and asks you to fill them. Without references, edits come out generic.
3. **Reads your brand and references.** It picks up logo colors, fonts, brand guide, and the pacing and caption style of videos you like, and how each animation moves. Then it writes a style guide (`ESTILO.md`) for you to approve.
4. **Transcribes** locally, for free and offline.
5. **Plans** cuts, titles, charts, zooms and sound effects, for one full video or several short clips (Reels/Shorts). It waits for your approval.
6. **Edits** in HyperFrames following the guide, with sounds you already have from the CapCut library or real recordings, and cuts on the beat when music leads. Before showing you, it evens out voice and color and checks that text is inside the Reels safe area and readable.
7. **Delivers** the MP4 plus a **fully editable CapCut project** for fine-tuning. Want a change later? It updates **the same project** and keeps your manual edits.

Already have a finished HyperFrames video? It skips straight to step 7.

### In CapCut

- **Text and captions** become native CapCut text, with the same font, weight, color, size, position, rotation and timing.
- **Solid-color tags** become the text's native background and grow with the text.
- **Every take** lands on the timeline: in sequence, overlapping or picture-in-picture. Zoom, pan, rotation and crossfades become keyframes. Crop, volume, color temperature and fades come along too.
- **Animated graphics, backgrounds, frames and logos** become transparent layers.
- **Sound effects and music** become one clip per sound, with volume matched to the final render. Where the music rises and dips, the keyframes come along.
- **Fonts** are downloaded or generated, then installed automatically.
- **Any format** works: vertical, horizontal or square.

## Install

You need [Claude Code](https://claude.com/claude-code), [CapCut desktop](https://www.capcut.com) and Python 3.9+ ([python.org](https://www.python.org); on Windows: `winget install -e --id Python.Python.3.12`). The installer offers the rest.

**Option 1: Claude Code plugin.** In Claude Code:

```
/plugin marketplace add ocvaudiovisual/hypervideo
/plugin install hypervideo@hypervideo
```

Then ask Claude to *"set up video editing"*. It checks and installs the rest.

**Option 2: installer.**

Windows (PowerShell):

```powershell
git clone https://github.com/ocvaudiovisual/hypervideo "$env:USERPROFILE\hypervideo"
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\hypervideo\install.ps1"
```

Mac / Linux:

```bash
git clone https://github.com/ocvaudiovisual/hypervideo ~/hypervideo && ~/hypervideo/install.sh
```

The installer copies the skills to `~/.claude/skills`, shows what's missing and asks before installing anything.

**Option 3: [skills CLI](https://github.com/vercel-labs/skills)** (Claude Code and other agents):

```bash
npx skills add ocvaudiovisual/hypervideo -g -a claude-code -s '*' -y
```

## Use

In a new folder for your project, ask Claude:

> I want to edit a video for Reels

Or, with a finished HyperFrames video:

> send this video to CapCut, editable, named "MY VIDEO"

After the project is created, **quit and reopen CapCut**. It only picks up new projects and fonts at startup.

## What's inside

| Skill | Does |
|---|---|
| `edicao-completa` | The whole flow: setup, folders, brand, references, style guide, transcription, plan, edit, sound, render and CapCut. |
| `capcut-editavel` | Converts a HyperFrames project into an editable CapCut project. |

These are installed separately, from their official authors:

- HyperFrames skills (`heygen-com/hyperframes`)
- Sound skills (`leonxlnx/earshot`: real-sound and earshot)

The skills talk to you in Portuguese by default. Ask in English and Claude follows.

## Limits

- **Word-by-word caption reveal** becomes a CapCut entry preset.
- **Some graphics stay baked into the video layer** and don't grow with the text: counters, continuously moving text, and boxes with an outline, glow or gradient.
- **Rounded corners** on a picture-in-picture window become square.
- **Color:** only the temperature is carried over. The converter warns you when there was more.
- **The final master limiter** is not reproduced.

## Privacy

The first time, Claude asks if it can open a thank-you page (felipealmeidavb.com/hypervideo/obrigado). It says thanks and adds one use to a count, with no name, email or anything from your project. If you say no, it does not open and Claude does not ask again.

## Caveats

- **Private format.** CapCut's project format is not public. The converter was built by reverse engineering and tested on CapCut 9.9, so a CapCut update may break it. The setup check warns when your version differs from the tested one.
- **Windows is untested.** The pack is designed for Windows but hasn't been tested on a PC yet. If something goes wrong, open an issue with the output of `skills/edicao-completa/scripts/preparar.py`.
- **Your existing projects are safe.** The converter only creates new CapCut projects, and backs up CapCut's project list before writing.
- **Large download on first use.** Transcription downloads a ~1.6 GB model.

## License

- **Code:** MIT.
- **Montserrat font** (`skills/capcut-editavel/fonts/`): SIL Open Font License 1.1. See `OFL.txt` in that folder.
- **Trademarks:** CapCut, HyperFrames and Claude belong to their owners. HyperVideo is independent: it is not a product of HeyGen (HyperFrames), ByteDance (CapCut) or Anthropic (Claude).
