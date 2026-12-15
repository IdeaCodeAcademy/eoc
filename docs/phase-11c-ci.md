# Manual compatibility checks

The [GitHub Actions configuration](../.github/workflows/eoc-matrix.yml) and
[GitLab CI configuration](../.gitlab-ci.yml) are prepared for operator review.
Only a manual workflow dispatch or web pipeline can start them. There are no
automatic push, merge request, pull request or scheduled triggers. No credentials,
package publication, deployment or artifact upload steps are included.

| Job | Checks | Runner requirements |
| --- | --- | --- |
| Offline | Repository and eight catalogs, offline unit tests and the separate synthetic evidence evaluation | Linux x86-64, Git, Bash, Python 3.11 through 3.14, writable temporary storage |
| Package | Build the local distribution, install the wheel offline into a clean path with spaces, compare the installed version and coverage data, run doctor and render the offline dashboard | Python 3.13 with venv and pip, Git and a native runner on each selected platform |
| Optional runtime | Validate the five Community series serially with disposable project data | Dedicated trusted Linux ARM64 worker, local Docker and Compose, reviewed preloaded images and pinned Community archives |

On GitHub, select the manual workflow on a reviewed ref. The package matrix
requests `ubuntu-24.04`, `ubuntu-24.04-arm`, `macos-15` and `windows-2025`.
Check [runner availability](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
for the repository and account. The [dispatch event](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onworkflow_dispatch)
requires the workflow to exist on the default branch. Checkout and Python setup
actions use exact commits with read-only repository permissions and credential
persistence disabled. Runtime is off by default. The runtime input must be
explicitly enabled on a protected ref. Register an isolated self-hosted worker
with `Linux`, `ARM64` and `eoc-disposable` labels. Configure environment protection
and review access to that worker before enabling any job.

On GitLab, use the web UI on trusted refs only. Provide an `eoc-python-docker`
x86-64 Docker executor for the full Python images in the offline job. Provide
native shell runners with `python` available under the tags `eoc-linux-amd64`,
`eoc-linux-arm64`, `eoc-macos` and `eoc-windows`. Use a protected, project-locked
shell runner with `eoc-disposable` and `linux-arm64` for the
[manual runtime job](https://docs.gitlab.com/ci/jobs/job_control/).
Protect the corresponding environment and restrict pipeline permissions.
The runtime job is offered only for protected refs and requires an operator action.

Both runtime jobs require `python3`, a local POSIX socket, GNU or BSD tar,
an absolute `EOC_SOURCES` directory containing `<series>/community.tar.gz`
for each [registry pin](../versions/runtime.json), writable private temporary
storage, sufficient memory and disk for one controlled environment, and
an isolated disposable host. Check `eoc runtime doctor --sources "$EOC_SOURCES"`
first. The runner does not pull images. The optional runtime jobs request the
browser stage as well. Preinstall Node.js, `playwright-core` on the trusted
runner's module search path and a compatible local Chromium build, with its
required Linux libraries. Allow ephemeral loopback connections. Incomplete
matrix runs return a nonzero exit status including a partial result when the
browser stage is unavailable. See the [runtime guide](phase-11c-quick-start.md).
Do not attach customer data, Enterprise code, shared production sockets or
operator secrets. Retain the private project only for authorized troubleshooting
and cleanup. Dispose of the isolated worker after review.

The offline and package jobs may need provider access to provision Python,
actions or base images. Package installation itself uses `--no-index` and
`--no-deps`. Missing runner capacity or a skipped optional job supplies no runtime
evidence. Local validation parsed both YAML files and checked the POSIX command
blocks. Hosted execution, provider policy validation and runner enrollment
remain **NOT RUN**.

For 16.0–18.0 the pinned 19.0 dependency image supplies the OS and Python,
with the packaged Odoo tree masked. Supply the additional PyPI wheels listed
by `eoc runtime list` in `$EOC_SOURCES/wheels/`. The 16.0 profile requires
decorator 4.4.2 and Werkzeug 2.0.2. Both 17.0 and 18.0 require decorator 5.1.1.
Each series runs its own Community archive.
