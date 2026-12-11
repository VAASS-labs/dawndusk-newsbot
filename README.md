# Dawn & Dusk World: automatic world news poster

It posts **3 times a day** (India time):

| Post | Time | Colour |
|---|---|---|
| Sunrise Brief | 6:00 AM | rose |
| Morning Brief | 11:00 AM | gold |
| Evening Brief | 6:00 PM | coral |
| Night Brief | 11:58 PM | blue |

Each post is **one single image** (1080x1350, the size that fills the most screen on Instagram and Facebook). It shows all 5 top stories:
- the **top story** in a large photo with its headline,
- **stories 2 to 5**, each with a photo thumbnail, headline, topic and sources,
- at the bottom, "Follow @yourpage" and the time of the next update, which brings people back.

The background uses the time-of-day colour with a soft dotted globe. In the caption, each story gets a short explanation, and the caption ends with "Which story matters most to you? Comment the number" to bring comments.

(If you ever want swipeable multi-slide posts instead, set `POST_STYLE=carousel`.)

How it works:
1. It reads BBC, Al Jazeera, DW, France 24, The Guardian, NPR, UN News and NYT.
2. It picks the 5 most important new stories. A story covered by several outlets at once ranks highest, and stories it already posted are skipped.
3. It rewrites each story in your own words with Claude (optional key) and credits the sources.
4. It finds a free photo for each story from **Pexels**.
5. It posts the carousel to your **Facebook Page** and your **Instagram** account.

It runs free on GitHub, so your computer does not need to be on.

### Why the photos come from Pexels and not from the news websites
News photos belong to Reuters, AP, Getty and the outlets themselves. If you repost them, your page can get copyright strikes or be removed. Pexels photos are free to use commercially. Each slide says "Representative image" and credits the photographer, so readers know the photo shows the place or theme, not the actual event. If no photo is found for a story, its spot shows a globe tile instead.

---

## Step 1: Create the channel

1. Create a **Facebook Page** (facebook.com/pages/create). Category: *News & Media Website*.
2. Create an **Instagram account** with the same name. In Instagram, go to Settings > Account type and switch it to a **Professional (Business or Creator)** account. The API cannot post to personal accounts.
3. Link them: on the Facebook Page, go to Settings > Linked accounts > Instagram > Connect.

## Step 2: Set your name

Change `BRAND_NAME`, `HANDLE` and `HASHTAGS` (in `settings.env`, or as GitHub variables in Step 5).

## Step 3: Get your Meta keys (one time, about 20 minutes)

1. Go to **developers.facebook.com** > My Apps > Create App > choose **Business**.
2. Add the products **Facebook Login for Business** and **Instagram** (Instagram API with Facebook Login).
3. Open **Graph API Explorer** (developers.facebook.com/tools/explorer):
   - Select your app, then click *Get User Access Token* and tick:
     `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
     `instagram_basic`, `instagram_content_publish`, `business_management`.
   - Click *Generate Access Token* and approve.
4. Make the token long-lived: open the **Access Token Debugger** (developers.facebook.com/tools/debug/accesstoken), paste the token, and click *Extend Access Token*.
5. Back in Graph API Explorer, paste the long-lived token and run `me/accounts`.
   The result shows your Page's `id` (this is **FB_PAGE_ID**) and its `access_token` (this is **FB_PAGE_TOKEN**). A Page token made from a long-lived user token does not expire.
6. Run `FB_PAGE_ID?fields=instagram_business_account`. The `id` it returns is **IG_USER_ID**.

Keep these keys secret. Anyone who has them can post to your Page.

## Step 4: Get the free photo key and the AI key

- **Pexels (photos, free):** sign up at pexels.com, go to pexels.com/api, and copy your API key. This is **PEXELS_API_KEY**.
- **Anthropic (rewriting, optional, a few cents a day):** go to console.anthropic.com > API Keys. This is **ANTHROPIC_API_KEY**. With it, the stories are in your own words and the photo searches are better.

## Step 5: Run it automatically on GitHub (free)

1. Create a free account at github.com, then create a **private** repository named `newsbot`.
2. Upload all of these files, including the `.github` folder. Tip: use GitHub Desktop, or *Add file > Upload files*.
3. In the repository, go to Settings > Secrets and variables > Actions:
   - **Secrets**: `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `IG_USER_ID`, `PEXELS_API_KEY`, `ANTHROPIC_API_KEY`.
   - **Variables**: `BRAND_NAME`, `HANDLE`, `HASHTAGS`.
4. Open the **Actions** tab > *Post world news* > **Run workflow** to post right away as a test.

After that it posts by itself at 6:00 AM, 11:00 AM, 6:00 PM and 11:58 PM.

- **How it stays on time:** each job starts about 12 minutes early, prepares everything, waits and then posts at the exact minute. GitHub sometimes starts jobs more than 12 minutes late. If that happens, the post goes out as soon as the job starts.
- **Free minutes:** this uses about 1,300 of a private repository's 2,000 free GitHub minutes a month.
- **To change the times:** edit `SLOTS` in `main.py` and the four `cron` lines in `.github/workflows/post-news.yml`. Cron times are in UTC, which is IST minus 5:30.

## Run it on your own computer instead (optional)

```
pip install -r requirements.txt
copy settings.env.example settings.env      (Windows; use cp on Mac/Linux) and fill it in
python main.py --dry-run                     # makes the image + captions in output/, posts nothing
python main.py --slot night --dry-run        # preview the Night Brief style
python main.py                               # posts for real
```

To schedule it on Windows, use Task Scheduler with three daily triggers at 10:50, 17:50 and 23:50 that run `python main.py --wait` in this folder. Your PC must be on at those times.

## Good practice for a news page

- Check each post at least once a day for the first week. Automated news can sometimes pick an awkward story or photo.
- Reply to comments in the first hour after a post. This helps more than anything else for reach.
- Instagram allows about 25 API posts a day, so 3 a day is well within the limit.
- To grow faster, also post a short Reel by hand a few times a week.
