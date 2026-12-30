# Aeri listening card for a GitHub profile

Aeri can publish a README-friendly SVG card through a scheduled GitHub Actions workflow. The workflow reads the public ListenBrainz profile that Aeri already sends playback updates and listens to. It runs in **your profile repository**; it does not need an Aeri-hosted server, a ListenBrainz token in GitHub, or any new permission in the Aeri desktop app.

The card shows the current ListenBrainz playing-now track when one is available. Otherwise, it shows the most recent public listen. GitHub Actions schedules are best-effort rather than real-time, and GitHub may cache README images, so treat the card as a periodically refreshed snapshot.

## Set it up

1. In Aeri, open **Settings › Connections**, connect ListenBrainz, and let Aeri send some listens. Make sure the ListenBrainz profile and listens you want to show are public.
2. In your public profile repository (the repository named after your GitHub username), create `.github/workflows/aeri-listening-card.yml` with the workflow below. Replace `YOUR_LISTENBRAINZ_USERNAME` with your ListenBrainz username.
3. Add `![Aeri listening card](./aeri-listening.svg)` to the profile `README.md`.
4. In the repository's **Settings › Actions › General**, allow workflows to have read and write permissions if the repository does not already permit the workflow to push commits.
5. Run **Actions › Update Aeri profile card › Run workflow** once to create the first SVG. The schedule then refreshes it about every 15 minutes when GitHub runs the job.

```yaml
name: Update Aeri profile card

on:
  workflow_dispatch:
  schedule:
    - cron: "*/15 * * * *"

permissions:
  contents: write

concurrency:
  group: aeri-profile-card
  cancel-in-progress: true

jobs:
  update-card:
    runs-on: ubuntu-latest
    steps:
      - name: Check out profile repository
        uses: actions/checkout@v4

      - name: Generate Aeri listening card
        uses: grapedjuice/aeri/.github/actions/listenbrainz-card@main
        with:
          listenbrainz-user: YOUR_LISTENBRAINZ_USERNAME
          output: aeri-listening.svg

      - name: Commit card when it changes
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add -- aeri-listening.svg
          if git diff --cached --quiet; then
            echo "The card has not changed."
            exit 0
          fi
          git commit -m "Update Aeri listening card"
          git push
```

To test this contribution before it is merged, temporarily replace the `uses:` value with `Biki-dev/ytm-rs/.github/actions/listenbrainz-card@feature/listenbrainz-profile-card`. Once the change is available from the upstream repository, use the upstream reference shown above.

The Action does not need secrets because it only reads public ListenBrainz endpoints. For a ListenBrainz-compatible server, set `api-root` to its public API root, such as `https://listen.example/1`. The card will not show data hidden by the ListenBrainz account's privacy settings.

## Run the generator locally

The generator uses only Python's standard library:

```sh
python3 .github/actions/listenbrainz-card/generate_card.py \
  --username YOUR_LISTENBRAINZ_USERNAME \
  --output aeri-listening.svg
```

Tests:

```sh
python3 -m unittest discover \
  -s .github/actions/listenbrainz-card \
  -p 'test_*.py'
```
