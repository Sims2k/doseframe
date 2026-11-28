# Doseframe package releases

The first PyPI release is `doseframe` 0.2.0 Alpha, the framework of Version 3. Version 0.1.0
exists only on TestPyPI: a checksum-order bug stopped its tag run after staging, so it was never
promoted. 0.1.1 carried the fix but was never tagged; V3 changed the public API (`ChooseStep`,
single-dose options, `label_required()`, `ProtocolTitle`), so the next version is 0.2.0. The source repository and its GitHub
Release notes stay private. Publishing a package makes the distributions available
on the corresponding package index.

## One-time setup

1. On TestPyPI and PyPI, register separate trusted publishers for project
   `doseframe`, repository `Sims2k/doseframe` and workflow `publish.yml`.
   Use the environment `testpypi` on TestPyPI and `pypi` on PyPI. Before the
   project exists, use a pending publisher. The account owner completes login
   and any two-factor authentication in the index UI. [PyPI trusted publishing
   setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
2. In GitHub repository settings, use the existing `testpypi` and `pypi`
   environments. Before changing either, save its non-secret configuration and
   deployment policies using the settings UI or `gh api repos/Sims2k/doseframe/environments/ENV`
   and `gh api repos/Sims2k/doseframe/environments/ENV/deployment-branch-policies`
   when custom policies are enabled. Select **Selected branches and tags**,
   add a **Tag** rule for `v*` and leave the branch rules empty. Record the original
   settings so they can be restored through the same settings UI if needed.
   [GitHub deployment environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
3. Before the first upload, check the project JSON endpoints on both indexes.
   HTTP 404 means the project is currently absent. Pending publishers reserve
   neither name. A TestPyPI upload claims the name only on TestPyPI. If another
   project occupies the PyPI name before production upload, stop for an owner
   decision.

   ```sh
   for index in https://test.pypi.org https://pypi.org; do
     curl --silent --show-error --max-time 20 --output /dev/null \
       --write-out "%{http_code} $index\n" "$index/pypi/doseframe/json"
   done
   ```

## Stage and publish

1. After approval to release, tag a commit already on `main` with its stable
   version, such as `v0.2.0`. Push that tag once. Both framework version
   declarations and the README doctest version must match it. The workflow
   runs the full Python, web and
   hospital browser CI, checks that the version is absent on both indexes, and
   retains the tested original wheel, source distribution and `SHA256SUMS`.
2. Wait for the workflow to verify both TestPyPI hashes, pass the installed
   README doctest and create a draft. Open the draft URL reported by the workflow.
   Check the exact tag and three assets. As `Sims2k`, publish the draft as a
   standard release. GitHub Release publication is the PyPI approval action.
3. Check the promotion run. It matches both attached distributions against
   TestPyPI before uploading them to PyPI. After upload it checks both PyPI
   hashes and runs the README against the installed PyPI version. Consider the
   release complete when these checks pass.

## Resume or recover

- Retry failed downstream staging jobs to reuse the original same-run artifact.
  After either index has accepted a file, a full staging rerun will stop at the
  pre-build version check. If the original files are gone, prepare a new version.
- If draft creation or attachment failed partway, download `doseframe-candidate`
  from the original tag run, for example with
  `gh run download RUN_ID -n doseframe-candidate -D candidate`. Confirm the
  existing release is still a draft for the unchanged tag. Compare every
  already attached asset byte-for-byte with its original, and validate both
  distributions against the TestPyPI JSON using the command below. As the
  owner, attach only missing files via `gh release upload TAG FILE`.
  Stop if any existing asset differs, the release has unexpected assets, or
  the draft was already published. Keep the original files available.
- If PyPI upload or its post-check fails, inspect the release assets and the
  exact-version JSON on both indexes before rerunning failed jobs as `Sims2k`.
  Some files may already be published. `skip-existing` allows a retry of
  identical files, and the post-upload check requires both hashes to match.
  A filename used for conflicting bytes cannot be reused.
- For a bad PyPI release, yank the affected version with a reason in PyPI's
  project settings and prepare a corrected version. Deleting a GitHub Release
  has no effect on PyPI. [PyPI yanking](https://docs.pypi.org/project-management/yanking/)

## Run local checks

Use an empty, absolute output directory. The release build stages the package
source outside the checkout so that Hatchling cannot include repository-level
VCS files. Each smoke check uses a fresh Python 3.13 environment outside the
checkout and runs the package README there.

```sh
dist=$(mktemp -d)
make release-build DIST="$dist"
uvx --from 'twine>=6.1' --with 'packaging>=24.2' twine check --strict "$dist"/*
for file in "$dist"/*; do
  make release-smoke VERSION=0.1.1 CANDIDATE="$file"
done
uv run python -m pytest tests/release -q
```

For a staged release, run the following from a checkout at the tagged commit
with refreshed tag and `origin/main` refs and the original artifact in
`candidate`.

```sh
tag=v0.1.1
sha=$(git rev-parse "refs/tags/$tag^{commit}")
curl --fail --retry 5 --retry-all-errors --max-time 20 --retry-delay 3 \
  "https://test.pypi.org/pypi/doseframe/${tag#v}/json" -o index.json
uv run python scripts/check_release.py hashes --tag "$tag" --sha "$sha" \
  --dist candidate/dist --checksums candidate/SHA256SUMS --index-json index.json
```
