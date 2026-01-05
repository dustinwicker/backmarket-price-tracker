# Setting Up GitHub Repository

Follow these steps to create a GitHub repository for this project:

## 1. Create Repository on GitHub

1. Go to [GitHub](https://github.com) and sign in
2. Click the "+" icon in the top right corner
3. Select "New repository"
4. Name it: `backmarket-price-tracker` (or your preferred name)
5. Description: "Web scraper and price tracking tool for MacBook Pro listings on BackMarket.com"
6. Choose **Public** or **Private** (your choice)
7. **DO NOT** initialize with README, .gitignore, or license (we already have these)
8. Click "Create repository"

## 2. Connect Local Repository to GitHub

After creating the repository on GitHub, run these commands:

```bash
cd /Users/dustinwicker/projects/backmarket

# Add all files (first commit)
git add .
git commit -m "Initial commit: BackMarket MacBook Pro price tracker"

# Add GitHub remote (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/backmarket-price-tracker.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## 3. Verify

Visit your repository on GitHub to verify all files are uploaded:
- `https://github.com/YOUR_USERNAME/backmarket-price-tracker`

## 4. Optional: Enable GitHub Pages

If you want to create a GitHub Pages site:

1. Go to your repository settings
2. Scroll to "Pages" section
3. Under "Source", select "main" branch and "/docs" folder (or root)
4. Click "Save"
5. Your site will be available at: `https://YOUR_USERNAME.github.io/backmarket-price-tracker`

## 5. Optional: Add Topics/Tags

On your repository page, click the gear icon next to "About" and add topics like:
- `web-scraping`
- `selenium`
- `price-tracking`
- `macbook`
- `python`

## 6. Optional: Add License

If you want to add a license:

```bash
# Create LICENSE file (example: MIT License)
# Or download from: https://choosealicense.com/
```

Then commit and push:
```bash
git add LICENSE
git commit -m "Add MIT license"
git push
```

## Future Updates

To push future changes:

```bash
git add .
git commit -m "Description of changes"
git push
```

