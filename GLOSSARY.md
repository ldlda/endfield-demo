# Endfield Helper

Terms used when configuring and running sign-in automations.

## Language

**Profile**: A saved identity and the settings an automation uses to access it. A profile is broader than a Chrome subprofile or a data-directory path.
_Avoid_: Account, Chrome profile (when referring to the whole saved identity)

**Automation**: The reusable behavior for a supported service, including claiming and logging in.
_Avoid_: Task (when referring to the reusable behavior)

**Task**: A named, runnable pairing of an automation and a profile. A task can run manually or through a schedule.
_Avoid_: Session, automation (when referring to a configured task)

**Schedule**: A recurring time at which one task should run. Multiple schedules can target the same task; a configured schedule does not imply that an operating-system task has been registered.
_Avoid_: Timer, trigger (when referring to the whole schedule)

**Catch-up**: One run when execution becomes available after one or more scheduled starts were missed.

**Retry policy**: A limit on additional attempts after failure and the delay between those attempts.
