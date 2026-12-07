# Run a street study

Use a corpus containing at least five normalized 960 × 540 RGB PNGs per class, under `photo/` and `generated/`. Serve the application with the corpus outside its static directory. Only the current image is served to its assigned session.

```sh
python -m pip install -r requirements-service.txt
python app.py --corpus /path/to/corpus --database /tmp/street-qa.sqlite
```

Open http://127.0.0.1:8080. Start the study and classify ten images. Reload midway to resume. Answers become final when submitted. The result counts a completed session once, including after a browser refresh. The baseline counts sessions for the current corpus version. Its denominator is trials from completed sessions. One session need not correspond to a unique person.

Use a separate service process and disposable database for QA. For a human study, point the public service at a persistent database, serve it behind HTTPS, and enable `--secure-cookie`. A new corpus version starts a separate baseline. The page shows that it is awaiting results when there are zero completed sessions.

Run `python -m unittest discover -s tests` for the ten-trial protocol check. It creates its own images and databases in a temporary directory.

## Pull request checks

Install both dependency files in one environment and run the same command as CI.

```sh
python -m pip install -r requirements.txt -r requirements-service.txt
python -m unittest discover -s tests -v
```

The combined check renders a new corpus, decodes the ten images served to a temporary session, checks their metadata and response headers, and verifies that an always-photograph response scores exactly five of ten. Its temporary database is discarded on exit.

## Host a frozen corpus

Build from the integrated revision to bake the generated and photographic stimuli into the image. Store the image digest and the corpus version from `/results` with the study report.

```sh
docker build -t street-study .
docker volume create street-study-results
docker run --name street-study --mount source=street-study-results,target=/data \
  -p 127.0.0.1:8080:8080 street-study
```

Route the public HTTPS endpoint to that loopback port. The default secure cookie needs HTTPS. For a local HTTP rehearsal, use a different volume and append `--port 8080` after the image name to replace the default secure-cookie argument. Keep that volume separate from the human study. A mounted volume preserves completed answers when the application container is replaced.

Before opening enrollment, record the deployed revision, corpus version, start time, planned collection window and inclusion rule. Count only completed ten-trial human sessions in the study database. Preserve the returned score and both denominators with the collection date. Describe recruitment, prior exposure to labeled study images, and any known repeat participation. Define how those exposures are handled before enrollment. When the study has no completed sessions, leave the starting score pending.

## Preserve the starting score

Copy the corpus version from the study's results when enrollment opens. After collection closes, export from the human study database using that version. The command opens SQLite read-only and writes aggregate JSON to standard output.

```sh
python study_results.py --database /path/to/results.sqlite --version "$STUDY_VERSION" \
  --context "$RECRUITMENT_AND_COLLECTION_DATES" > starting-score.json
```

The report includes the overall and per-class counts, the number of completed sessions, the collection context and export time. Partial sessions are excluded. An unknown or empty cohort exits with an error. Keep QA exports with their QA evidence.

## Check corpus parity across platforms

The ARM64 corpus parity workflow runs on macOS and Linux when a pull request changes the renderer, corpus inputs or pinned renderer dependencies. It builds the ten normalized images independently, runs the road-plane regression on both systems, and compares the SHA-256 digest for each relative image path. Only the digest lists are uploaded. Use the workflow's manual dispatch to compare an existing branch.

## Enroll the first human cohort

Use a fresh volume for the measured cohort. Run the image with `--secure-cookie --invite-only` after the image name. Open the public HTTPS entry page and record the corpus version returned by `/results`. Keep automated rehearsals on a separate service and volume.

Before distributing invitations, set the enrollment closing date or completed-session target. Give one invitation, through a private channel, to each recruited volunteer who has never taken the study and has not seen its labeled stimuli. Record the recruitment channel and the number of invitations issued, without names in the study database. Each invitation works at most once and the participant's existing browser can resume. If a browser loses its session cookie, treat the abandoned attempt as incomplete. Confirm it did not finish before issuing any replacement.

Issue a batch on the study host, substituting the measured corpus version and planned number of invitations.

```sh
docker exec street-study python study_enrollment.py --database /data/results.sqlite \
  --version "$STUDY_VERSION" --count "$INVITATION_COUNT"
```

Share each printed code once. Treat undistributed codes as private. At the planned cutoff, stop the public study container. This freezes admissions and answers, including sessions still in progress. Export the completed invited cohort from the stopped service’s read-only volume.

```sh
docker stop street-study
docker run --rm --network none --entrypoint python \
  --mount source=street-study-results,target=/data,readonly street-study \
  study_results.py --database /data/results.sqlite --version "$STUDY_VERSION" \
  --enrolled-only --context "$RECRUITMENT_AND_COLLECTION_DATES" > starting-score.json
```

Publish the pooled correct / trial counts, both per-class denominators, completed sessions, the corpus version and recruitment context. Invitation use restricts admission to recruited volunteers. The study operator verifies recruitment and tracks any known repeat participation.

## Run the static GitHub Pages study

The Pages cohort uses a separate frozen deck. Build it from the normalized corpus with `python build_pages.py CORPUS PUBLIC PRIVATE`, using new, disjoint directories. Publish only `PUBLIC` to the Pages source branch. Keep the answer file and private decryption key in `PRIVATE` out of Git and public logs, including after publication of the score.

Select an enrollment cutoff before scoring. Ask first-time volunteers to complete the ten trials without looking up the images. Participants submit one encrypted GitHub issue each. The issue author is public. Treat the submissions as a self-selected volunteer sample and report the account-based deduplication and possible repeat participation.

At cutoff, archive the project issue data in the private study folder. GitHub's `lastEditedAt` field records edits separately from routine issue activity. Select the numbers of genuine, eligible submissions while the ballots are still encrypted. Use one ballot per account and require both submission and any ballot edits to precede the deadline. If a fresh snapshot shows a later edit, use an archived copy captured at cutoff or leave that issue out. Save the selected issue numbers as a JSON array of integers. No participant names, issue identifiers or individual guesses belong in the published score.

```sh
umask 077
gh api graphql --paginate --slurp -f query='query($endCursor:String) {
  repository(owner:"swarmland",name:"a-procedural-city-people-can-t-tell-from-real-st") {
    issues(first:100,after:$endCursor,states:[OPEN,CLOSED]) {
      pageInfo { hasNextPage endCursor }
      nodes { number title body createdAt lastEditedAt author { __typename ... on User { databaseId } } }
    }
  }
}' > "$PRIVATE/github-issues.json"
jq -e '[.[] | .data.repository.issues.nodes[] | {
  number, title, body, created_at: .createdAt, last_edited_at: .lastEditedAt,
  user: {type: .author.__typename, id: .author.databaseId}
}]' "$PRIVATE/github-issues.json" > "$PRIVATE/issues.json"
python score_pages_ballots.py "$PRIVATE" "$PRIVATE/issues.json" "$PRIVATE/accepted.json" \
  --cutoff 2026-12-14T23:59:00Z --context "$RECRUITMENT_AND_COLLECTION_DATES"
```

Publish the corpus version, completed-session count, total and per-class correct / trial counts, and recruitment context. With no eligible completed submissions, leave the starting score pending. The static page gives the same experience for both classes. Public access makes intentional source lookup possible, so the comparison relies on participants following the instructions.
