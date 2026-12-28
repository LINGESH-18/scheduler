# Daily learning pages

Two pages update every morning on GitHub, without a computer of your own being on. The notes do not change by themselves:

- `upsc/`: daily current affairs links
- `3d/`: projects and papers on LiDAR, point clouds, 3D reconstruction, NeRF, RANSAC and mmWave radar
- `nptel/`: notes for NPTEL lecture videos, by subject, shared under CC BY-NC-SA. Notes are in `nptel/courses/`; run `python nptel/build.py` after changing them

## Set it up once

1. Sign in to GitHub with your own personal account and create a **public** repository named `scheduler`. Leave it empty.
2. Open **Settings > Pages** and set **Source** to **GitHub Actions**.
3. On the repository's main page choose **uploading an existing file**. Drag in everything inside this folder, including the `.github` folder, and commit to `main`.
4. Open **Actions > Daily update** and wait for the green tick, about 5 minutes. If it did not start, press **Run workflow**.
5. Your links are `https://lingesh-18.github.io/scheduler/upsc/` and `https://lingesh-18.github.io/scheduler/3d/`.

If `.github` did not upload, choose **Add file > Create new file**, name it `.github/workflows/update.yml`, and paste in the contents of that file.

## Look after it

- It runs at about 6:17 AM India time, with a second try at 9:47 AM. GitHub can start late.
- If GitHub emails that the schedule was paused, open **Actions > Daily update** and enable it again.
- The study plan is in `upsc/plan.json`. Exam dates are in `upsc/index.html`.

## Use

Made solely for learning and enlightenment. Free for personal study and non-commercial use only. No licence is offered for any other use. Please do not sell it or use it in paid courses. News, projects and papers belong to their owners; these pages only link to them. Not connected with UPSC.
