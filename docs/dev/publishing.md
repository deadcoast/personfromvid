# Publishing milktk to PyPI

The distribution and command are named `milktk`. This fork is hosted at
[deadcoast/personfromvid](https://github.com/deadcoast/personfromvid); changing the
Python package name does not rename the repository or create a PyPI project.
Use the [source installation instructions](../../README.md#install-milktk) until
a release from this fork has been published and verified.

Two publishing paths are present in the repository. Choose one for each version:

- **GitHub release workflow:** [publish.yml](../../.github/workflows/publish.yml)
  builds and uploads when a GitHub release is **published**, using PyPI Trusted Publishing.
  Pushing a commit or tag alone does not trigger this workflow.
- **Manual upload:** `make publish` builds and uploads locally using Twine credentials.
  It is an alternative to the GitHub workflow, not an additional step after it.

## Prepare a release

1. Install the development environment with `uv sync --extra dev`.
2. Run the relevant tests and checks, and review the package contents.
3. Update the version in `pyproject.toml`, then run `uv lock` to refresh the lockfile.
4. Build and check the distributions:

   ```bash
   uv build
   uvx twine check dist/*
   ```

5. Ensure `dist/` contains only the intended release files before any upload.
6. Commit the release changes and tag the same commit as `v{version}`.

The examples use the existing tooling in this repository. Neither a successful build
nor the configured PyPI URL establishes that the `milktk` project is registered or
that publishing permissions have been configured.

## GitHub release workflow

Before the first upload, confirm that the maintainer can publish under the `milktk`
name. Configure a Trusted Publisher on the existing project, or a pending publisher
if the project does not yet exist. A pending publisher does not reserve the project
name. See PyPI's guides for [existing projects](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
and [new projects](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

The publisher settings must match this repository's workflow:

| Setting | Value |
| --- | --- |
| PyPI project | `milktk` |
| GitHub owner | `deadcoast` |
| GitHub repository | `personfromvid` |
| Workflow filename | `publish.yml` |
| GitHub environment | `pypi` |

After configuring the publisher and the GitHub `pypi` environment:

1. Push the release commit and its version tag.
2. Publish a GitHub release for that tag in `deadcoast/personfromvid`.
3. Follow the **Publish to PyPI** Actions run. It builds the distributions, checks
   them with Twine, and uploads through Trusted Publishing.
4. Verify the expected version and files on the [milktk PyPI project page](https://pypi.org/project/milktk/).
   Add PyPI installation instructions and release badges only after this verification.

This workflow uses its `id-token: write` permission for Trusted Publishing; it does
not require a long-lived PyPI API token in the workflow file.

## Manual upload alternative

For a local release, use a PyPI API token with permission to publish this project.
The Makefile's `clean` target uses `rm`, so run it with Make and a compatible shell.

```bash
make publish
```

The target cleans old build files, builds, checks, and uploads using `uvx twine`.
When prompted, use `__token__` as the username and the PyPI API token as the password.
Keep credentials out of repository files.

Do not then trigger the GitHub upload for the same distribution files. Verify the
published version and files before documenting the release as available.
