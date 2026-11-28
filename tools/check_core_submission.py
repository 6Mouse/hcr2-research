"""Limit public PRs to one enrolled matching candidate."""
import argparse
import json
import subprocess
import sys

from core_matches import CATALOG, candidate_path, read_matches


def submitted_candidate(paths, matching_ids, title, allow_maintenance=False):
    titled_match = title and title.startswith('[ARM64-')
    if allow_maintenance and not titled_match and not any(
            path.startswith('matching/candidates/') for path in paths):
        return None
    allowed = {candidate_path(identifier).as_posix() for identifier in matching_ids}
    if len(paths) != 1 or paths[0] not in allowed:
        raise ValueError('Submit exactly one open matching/candidates/<ID>.cpp file. See AGENT_BRIEF.txt.')
    candidate = paths[0]
    identifier = candidate.rsplit('/', 1)[-1][:-4]
    if title is not None and not title.startswith(f'[{identifier}] '):
        raise ValueError(f'Start the PR title with [{identifier}].')
    return candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base')
    parser.add_argument('result')
    parser.add_argument('--title', help='PR title for a function submission')
    parser.add_argument('--candidate-id', action='store_true', help='Print only the validated task ID')
    parser.add_argument('--allow-maintenance', action='store_true', help='Allow maintainer-only changes')
    args = parser.parse_args()
    try:
        baseline = json.loads(subprocess.check_output(['git', 'show', f'{args.base}:baseline.json']))
        matches = subprocess.check_output(['git', 'show', f'{args.base}:{CATALOG}'])
        matching_ids = [entry['id'] for entry in read_matches(matches, baseline)['functions']
                        if not entry.get('verified_on')]
        output = subprocess.check_output(['git', 'diff', '--no-renames', '--name-only', '-z',
                                          args.base, args.result, '--'])
        paths = output.decode('utf-8').rstrip('\0').split('\0') if output else []
        candidate = submitted_candidate(paths, matching_ids, args.title, args.allow_maintenance)
        if candidate:
            tree = subprocess.check_output(['git', 'ls-tree', args.result, '--', candidate])
            if not tree.startswith(b'100644 blob '):
                raise ValueError('The submitted candidate must be a regular C++ source file.')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f'Core submission check failed: {exc}', file=sys.stderr)
        return 1
    if args.candidate_id:
        if candidate:
            print(candidate.rsplit('/', 1)[-1][:-4])
    else:
        print('Core contribution paths passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
