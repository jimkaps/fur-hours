# Fur Hours pilot: real volunteers, real numbers

Goal: replace "a pilot would measure this" in the Writeup with real figures before 28 Feb 2027:
how much honest work the checker accepts, how many tricks it catches, how easy it feels and whether
people would do it again. 10 to 20 people is enough for a first number; it is not a large study.

## 1. Invite people (your step)
Send this to friends, colleagues or a pet-lover group (edit freely):

> Hi! I'm testing a small app for animal shelters for a Kaggle hackathon. Sponsors would pay a shelter a few
> ringgit for each real piece of volunteer work, like a short story or social post for a pet that's waiting for a
> home. It takes about 5 minutes: https://jimkaps.github.io/fur-hours/?pilot=1
> Write for 2 or 3 pets honestly. If you like, try once to trick it. Then press "Copy my results" and paste them
> back to me here. Please don't include your name or contact details in what you write. Thank you!

Nothing is sent anywhere automatically: the app runs in their browser and they choose to paste their results
back. No names are collected.

## 2. Save the replies
Save each pasted reply as one file in `data/pilot/` (git-ignored), for example `data/pilot/01.txt`. Any extra
text around the JSON is fine.

## 3. Get the numbers
    python -I src/pilot_report.py data/pilot

Then tell Claude the output: it adds a short "Pilot" paragraph to the Writeup (and the Kaggle Writeup), with the
sample size stated and the self-labels described as the volunteers' own.
