# Run a street study

Use a corpus containing at least five normalized 960 × 540 RGB PNGs per class, under `photo/` and `generated/`. Serve the application with the corpus outside its static directory. Only the current image is served to its assigned session.

```sh
python -m pip install -r requirements-service.txt
python app.py --corpus /path/to/corpus --qa
```

Open http://127.0.0.1:8080. Start the study and classify ten images. Reload midway to resume. Answers become final when submitted. The result counts a completed session once, including after a browser refresh. The baseline counts sessions for the current corpus version. Its denominator is trials from completed sessions. One session need not correspond to a unique person.

The `--qa` flag creates a disposable database, serves only on loopback, and hides the public aggregate. For a human study, point the public service at a persistent database, serve it behind HTTPS, and enable `--secure-cookie`. A new corpus version starts a separate baseline. The page shows that it is awaiting results when there are zero completed sessions.

Run `python -m unittest discover -s tests` for the ten-trial protocol check. It creates its own images and databases in a temporary directory.

## Pull request checks

Install both dependency files in one environment and run the same command as CI.

```sh
python -m pip install -r requirements.txt -r requirements-service.txt
python -m unittest discover -s tests -v
```

The combined check renders a new corpus, decodes the ten images served to a temporary session, checks their metadata and response headers, and verifies that an always-photograph response scores exactly five of ten. Its temporary database is discarded on exit.

The study keeps the class mix and public baseline off the active trial screen. Screen readers receive the new trial number, and keyboard focus moves to the results heading at completion.
