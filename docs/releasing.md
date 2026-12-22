# Releasing

Configure the dedicated `release` GitHub environment with required human reviewers and restrict deployments to main before first use. Manual dispatch is not a substitute for environment protection. Repository rulesets should protect version tags against unauthorized creation, update and deletion while permitting the authorized release workflow to create tags. Verify compatibility with the repository's token and ruleset configuration.

Dispatch Release on main with an exact numeric semantic version, such as v0.1.0. Prerelease/build suffixes and moving version aliases are intentionally unsupported. The workflow validates the request, runs the existing offline CI on the dispatch commit, then waits for the release environment. Review the commit and integration evidence before approving publication.

The publication job rechecks main and creates an exact lightweight tag using the create-only GitHub API, then publishes a GitHub release with generated notes. Only publication receives contents: write. No automatic release or tag update is configured. The branch check is not atomic with tag creation; the tag always targets the tested SHA even if main advances in that interval.

If tag creation succeeds but release publication fails, the tag is intentionally retained. A rerun will reject the existing tag. An authorized administrator must verify the tag target and CI evidence before manually completing the release with `gh release create VERSION --verify-tag --generate-notes --repo OWNER/REPO`. Never move or silently delete a release tag to recover. Independent administrative access remains necessary for recovery.

The workflow does not enforce environment protection or rulesets itself. Offline CI does not exercise cross-run apply; complete integration regression checks separately before approving a release. Consumers should pin commit SHAs and use dependency management for updates.
