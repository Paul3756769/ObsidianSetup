Ok, the demo_vault contains test notes in a notes/ folder and a configuration/ folder that is shipped to production via git.

a notes folder exists also in production. notes are in standard md+YAML frontmatter format, with wikilinks. Dataview and bases should not exist there

inside the configuration folder, there are
- templates/: platform agnostic, but in obsidian compatible mustache format (never use stuff like templater)
- scripts/: general purpose python scripts, to be used from obsidian and outside. the goal is to migrate functions there
- obsidian/: all obsidian-specific config files like dashboards using bases and dataview which are not portable, but operate on the notes and can be replicated on demand. subfolders: bases, dataview, dashboards
- whitepaper.md: documents the current state of the config. it shall be always up do date. every mayor change starts with suggesting a new whitepaper. every spontaneous changes must be reflected there too

version control is done by git. the config folder is a git repository