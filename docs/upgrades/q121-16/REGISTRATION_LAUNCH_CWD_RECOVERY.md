# Producer Launch Directory Recovery

The race-safe successor stopped before subprocess launch: the controller used
the receipt label to choose cwd, treating `producer-successor` as a consumer
and selecting the not-yet-created target. No replacement producer hook, artifact
or account ran. Preserve that prelaunch FAIL and cost; the producer root remains
unused. This is a second identified harness error, not a financial failure.

Remove label-based cwd inference. Pass/validate the repository directory for
producer and the fresh target for consumer explicitly, with cold positive/
missing-target/unregistered-directory checks. Seal a distinct launch entry;
then perform the still-unused one replacement producer with a unique command
receipt, followed by the already granted target/three-call consumer only on PASS.
No core/native/recipe change, extra producer retry after an actual new hook
failure, cap/deadline reset or successful-case rerun. Same08:07:17UTC grant.
