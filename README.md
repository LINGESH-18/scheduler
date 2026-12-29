# Daily learning pages

Two pages update every morning on GitHub, without a computer of your own being on:

- `upsc/`: daily current affairs links
- `3d/`: projects and papers on LiDAR, point clouds, 3D reconstruction, NeRF, RANSAC and mmWave radar

## Set it up once

1. Sign in to GitHub with your own personal account and create a **public** repository named `scheduler`. Leave it empty.
2. Open **Settings > Pages** and set **Source** to **GitHub Actions**.
3. On the repository's main page choose **uploading an existing file**. Drag in everything inside this folder, including the `.github` folder, and commit to `main`.
4. Open **Actions > Daily update** and wait for the green tick, about 5 minutes. If it did not start, press **Run workflow**.
5. Your links are `https://lingesh-18.github.io/scheduler/upsc/` and `https://lingesh-18.github.io/scheduler/3d/`.

If `.github` did not upload, choose **Add file > Create new file**, name it `.github/workflows/update.yml`, and paste in the contents of that file.

## Look after it

- It tries every half hour from about 5:41 to 11:11 AM India time, then hourly until night. The first try that works saves the day and later tries skip it. GitHub can start late or miss a try. A second timer, `timer.yml`, checks three times an hour and starts the update if today is missing.
- If GitHub emails that the schedule was paused, open **Actions > Daily update** and enable it again.
- The study plan is in `upsc/plan.json`. Exam dates are in `upsc/index.html`.

## Use

Made solely for learning and enlightenment. Free for personal study and non-commercial use only. No licence is offered for any other use. Please do not sell it or use it in paid courses. News, projects and papers belong to their owners; these pages only link to them. Not connected with UPSC.
