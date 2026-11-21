# Decisions

Why this project is built the way it is, oldest first. One entry per decision that changes a
contract, a dependency, a data format or the architecture; IDs are consecutive and never reused.

<!-- Entry format:
### ADR-NNN: <decision in one line>
- **Date**: YYYY-MM-DD
- **Status**: Accepted
- **Context**: <what forced the decision>
- **Decision**: <what was decided>
- **Consequences**: <what follows, including what it costs>
-->

### ADR-001: Replay logs carry their own rules context
- **Date**: 2026-11-21
- **Status**: Accepted
- **Context**: A Keystone --actions log reaches GameModule.update as frames only; seed, difficulty and goal would otherwise come from the replaying process's defaults and silently diverge.
- **Decision**: save_actions writes run_seed, run_difficulty and run_goal markers into the first frame's held list; game.update consumes them once, re-seeds the sim and disables the intro so restarts stay in play; reset() re-seeds from the run seed.
- **Consequences**: Any exported run replays exactly under the default factory, at the cost of three synthetic held names on one frame and re-tuning on the first replay tick.

### ADR-002: Profile preferences are additive to schema 1
- **Date**: 2026-11-21
- **Status**: Accepted
- **Context**: Difficulty, endless mode and mute were added after the first profile was written; bumping the schema would have discarded every existing player's records.
- **Decision**: Keep schema 1 and add validated fields with conservative defaults (normal, campaign, music on); load_profile and save_profile both sanitize unknown or wrongly typed values.
- **Consequences**: Old and corrupt profiles silently upgrade with safe defaults, at the cost of never being able to distinguish a genuinely absent preference from the default.
