# Vista

## Project layout

- `src/vista/` contains the application package, bundled song data, and assets.
- `src/run.py` is the local and PyInstaller entry point.
- `scripts/` contains release and developer utilities.
- `docs/` contains the user documentation.

To run from a checkout, install dependencies with `python -m pip install -r requirements.txt`, then launch `python src/run.py`.

An application created to replace easyworship in our church, since EasyWorship wasn't providing the features we mainly needed. 
### The main feature provided here is the output window supporting no background color, so it's easy to display contents on OBS without blocking anything below it.
This is all we wanted from Easyworship and didn't find. so here we are

# Features: 
- Nyimbo Za Kristo songs are built in by default. With possibility to add Hymns and other forms of lyrics
- Offline-first approach. The app is offline, once installed can display the lyrics without needing an internet connection
- Save and quickly reuse individual announcements, with an optional marquee display

## Generate release notes

Generate Markdown notes from commits since the latest reachable Git tag:

```bash
python scripts/generate_changelog.py --output release-notes.md
```

To generate notes for an existing release tag, pass its version and tag, for example `--version 0.1.2 --to v0.1.2`. You can also set an explicit commit range with `--from` and `--to`.



# Upcoming features
- Run the controller window on a different machine from the output window. This could enable multiple people collaborating to do different tasks in the media room setting instead of having one computer be used for switching stuff on OBS and still switching stuff on Vista (which can be demanding when worshipping)
- Build an online store for lyrics for popular books like songbooks in local languages, Bibles and own composition songs

- Auto-scroll. Not sure yet how I would do it, but it will be great to  have this feature especially for own compositions by setting the appropriate tempo that's being used and see the lyrics change on their own. 
**This might require us to turn this simple app into a music sheet and use sheet timing for scrolling**

> if you land here, you're probably interested in the project. We would welcome suggestions and how to make the app more interesting. Just open an issue. We dont get any so we'll for sure see yours
