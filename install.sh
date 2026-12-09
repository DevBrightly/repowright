#!/bin/sh
# RepoWright installer for macOS and Linux.
#
#   curl -LsSf https://raw.githubusercontent.com/DevBrightly/repowright/main/install.sh | sh
#
# Environment:
#   REPOWRIGHT_VERSION  install a specific version from PyPI
#   REPOWRIGHT_FROM     install from a local path or Git URL instead
#
# Options:
#   --dry-run           print the steps without changing anything
#   -h, --help          show this help

set -eu

say() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Install RepoWright on macOS and Linux.

Usage:
  install.sh [--dry-run]

Environment:
  REPOWRIGHT_VERSION  install a specific version from PyPI
  REPOWRIGHT_FROM     install from a local path or Git URL instead

The installer adds uv when it is missing, then installs RepoWright with
`uv tool install`. It never needs sudo.
EOF
}

dry_run=0
for arg in "$@"; do
    case "$arg" in
        --dry-run) dry_run=1 ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $arg. Try --help." ;;
    esac
done

case "$(uname -s)" in
    Linux) platform="Linux" ;;
    Darwin) platform="macOS" ;;
    *)
        die "Unsupported operating system. Use install.ps1 on Windows."
        ;;
esac

case "$(uname -m)" in
    x86_64|amd64) arch="x86_64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) arch="$(uname -m)" ;;
esac

say "Installing RepoWright on $platform ($arch)."

if ! command -v git >/dev/null 2>&1; then
    warn "Git was not found. RepoWright needs Git to save and send your work."
    say "  Install Git first: https://git-scm.com/downloads"
    say ""
fi

if ! command -v uv >/dev/null 2>&1; then
    say "uv is not installed. Installing it now..."
    if [ "$dry_run" -eq 1 ]; then
        say "  would run: curl -LsSf https://astral.sh/uv/install.sh | sh"
    else
        curl -LsSf https://astral.sh/uv/install.sh | sh
    fi
    PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    export PATH
fi

if [ "$dry_run" -eq 0 ] && ! command -v uv >/dev/null 2>&1; then
    die "uv is still not on PATH. Open a new terminal and run this installer again."
fi

if [ -n "${REPOWRIGHT_FROM:-}" ]; then
    target="$REPOWRIGHT_FROM"
elif [ -n "${REPOWRIGHT_VERSION:-}" ]; then
    target="repowright==$REPOWRIGHT_VERSION"
else
    target="repowright"
fi

say "Installing $target with uv..."
if [ "$dry_run" -eq 1 ]; then
    say "  would run: uv tool install --force $target"
else
    if ! uv tool install --force "$target"; then
        if [ -z "${REPOWRIGHT_FROM:-}" ] && [ -z "${REPOWRIGHT_VERSION:-}" ]; then
            warn "The PyPI install failed. Trying the GitHub repository instead."
            uv tool install --force \
                "git+https://github.com/DevBrightly/repowright.git"
        else
            die "uv could not install RepoWright."
        fi
    fi
fi

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *)
        say ""
        say "Add RepoWright to your PATH for new terminals:"
        say '  export PATH="$HOME/.local/bin:$PATH"'
        ;;
esac

say ""
say "RepoWright is installed."
say ""
say "Next steps:"
say "  rw doctor    check Git, GitHub CLI, and your project folders"
say "  rw           see your projects and choose what to do"

shell_name=${SHELL:-}
shell_name=${shell_name##*/}
case "$shell_name" in
    bash|zsh|fish)
        say ""
        say 'Optional: enable `rw cd` by adding this to your shell profile:'
        say "  eval \"\$(rw shell-init $shell_name)\""
        ;;
esac
