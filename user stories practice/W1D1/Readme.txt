# Git & GitHub – Complete Command Reference

A beginner-friendly reference for the most commonly used Git and GitHub commands, including repository management, commits, branches, remote repositories, collaboration, conflict resolution, and undoing changes.

## 1. Git Configuration

Configure your Git username and email.

```bash
git config --global user.name "Your Name"
git config --global user.email "your@email.com"
```

Check configurations:

```bash
git config --list
git config --global user.name
git config --global user.email
```

---

## 2. Initialize a Repository

Create a new Git repository in the current folder.

```bash
git init
```

Check repository status:

```bash
git status
```

---

## 3. Add Files to Staging

Add a specific file:

```bash
git add filename.py
```

Add multiple files:

```bash
git add file1.py file2.py
```

Add all modified and untracked files:

```bash
git add .
```

Add all changes, including deletions:

```bash
git add -A
```

---

## 4. Commit Changes

Save staged changes into Git history.

```bash
git commit -m "Initial commit"
```

Commit with a descriptive message:

```bash
git commit -m "Add Python iterator implementation"
```

Add and commit tracked changes in one step:

```bash
git commit -am "Update README documentation"
```

> `-am` does not automatically include new, untracked files. You must use `git add` for those first.

---

## 5. Check Repository Status and History

```bash
git status
git log
git log --oneline
git log --oneline --graph --all
git show
git diff
git diff --staged
```

| Command | Purpose |
|---|---|
| `git status` | Shows current changes and branch |
| `git log` | Shows commit history |
| `git log --oneline` | Displays compact commit history |
| `git log --oneline --graph --all` | Visualizes branches and commits |
| `git show` | Shows details of a commit |
| `git diff` | Shows unstaged differences |
| `git diff --staged` | Shows staged differences |

---

## 6. Branch Management

Create a new branch:

```bash
git branch feature-name
```

Create and switch to a new branch:

```bash
git checkout -b feature-name
```

Modern alternative:

```bash
git switch -c feature-name
```

List all local branches:

```bash
git branch
```

List all branches, including remote branches:

```bash
git branch -a
```

Switch to another branch:

```bash
git checkout main
```

Modern alternative:

```bash
git switch main
```

Rename the current branch:

```bash
git branch -m new-branch-name
```

Delete a local branch:

```bash
git branch -d feature-name
```

Force-delete a local branch:

```bash
git branch -D feature-name
```

---

## 7. Connect to GitHub (Remote Repository)

Add a remote repository:

```bash
git remote add origin https://github.com/username/repository.git
```

Check remote repositories:

```bash
git remote -v
```

Change the remote URL:

```bash
git remote set-url origin https://github.com/username/repository.git
```

Remove a remote:

```bash
git remote remove origin
```

---

## 8. Push Changes to GitHub

Push the current branch:

```bash
git push
```

Push a branch for the first time and set upstream:

```bash
git push -u origin branch-name
```

Push the main branch:

```bash
git push origin main
```

Push all local branches:

```bash
git push --all origin
```

---

## 9. Clone a Repository

Download an existing GitHub repository to your local machine.

```bash
git clone https://github.com/username/repository.git
```

Clone into a folder with a custom name:

```bash
git clone https://github.com/username/repository.git my-folder
```

---

## 10. Pull Changes from GitHub

Fetch and merge the latest changes from the remote branch:

```bash
git pull
```

Pull from a specific branch:

```bash
git pull origin main
```

Pull using rebase:

```bash
git pull --rebase origin main
```

---

## 11. Fetch Changes

Download remote changes without merging them into the current branch.

```bash
git fetch
```

Fetch from a specific remote:

```bash
git fetch origin
```

Fetch all remotes:

```bash
git fetch --all
```

Compare local and remote branches:

```bash
git diff main origin/main
```

---

## 12. Merge Branches

Switch to the branch where you want to merge changes:

```bash
git switch main
```

Merge another branch into the current branch:

```bash
git merge feature-name
```

Example:

```bash
git switch main
git merge add-profile
```

---

## 13. Rebase

Reapply your branch commits on top of another branch.

```bash
git rebase main
```

Rebase using the remote main branch:

```bash
git fetch origin
git rebase origin/main
```

Continue after resolving conflicts:

```bash
git rebase --continue
```

Abort the rebase:

```bash
git rebase --abort
```

---

## 14. Resolve Merge Conflicts

When a conflict occurs:

1. Open the conflicted file.
2. Identify the conflict markers.
3. Choose or combine the required changes.
4. Remove the conflict markers.
5. Stage the resolved file.
6. Complete the merge or rebase.

Conflict markers look like:

```text
<<<<<<< HEAD
Your current changes
=======
Incoming changes
>>>>>>> feature-branch
```

After resolving a merge conflict:

```bash
git add filename
git commit
```

For a rebase conflict:

```bash
git add filename
git rebase --continue
```

Abort a merge:

```bash
git merge --abort
```

Abort a rebase:

```bash
git rebase --abort
```

---

## 15. Undo Changes

### Discard unstaged changes in a file

```bash
git restore filename
```

### Unstage a file

```bash
git restore --staged filename
```

### Unstage all files

```bash
git restore --staged .
```

### Revert a commit safely

```bash
git revert commit-id
```

### Reset the last commit but keep changes staged

```bash
git reset --soft HEAD~1
```

### Reset the last commit but keep changes unstaged

```bash
git reset HEAD~1
```

### Reset and discard all changes from the last commit

```bash
git reset --hard HEAD~1
```

> Warning: `git reset --hard` permanently discards uncommitted changes. Use it carefully.

---

## 16. Delete Files

Delete a file and stage the deletion:

```bash
git rm filename
```

Delete a file from Git tracking but keep it locally:

```bash
git rm --cached filename
```

Remove a directory from Git tracking:

```bash
git rm -r foldername
```

---

## 17. Stash Changes

Temporarily save changes without committing them.

```bash
git stash
```

Stash with a description:

```bash
git stash push -m "Work in progress"
```

List stashes:

```bash
git stash list
```

Apply the latest stash:

```bash
git stash apply
```

Apply and remove the stash:

```bash
git stash pop
```

Apply a specific stash:

```bash
git stash apply stash@{0}
```

Delete the latest stash:

```bash
git stash drop
```

Delete all stashes:

```bash
git stash clear
```

---

## 18. Tags

Create a tag:

```bash
git tag v1.0
```

Create an annotated tag:

```bash
git tag -a v1.0 -m "Version 1.0 release"
```

List tags:

```bash
git tag
```

Push a tag to GitHub:

```bash
git push origin v1.0
```

Push all tags:

```bash
git push origin --tags
```

Delete a local tag:

```bash
git tag -d v1.0
```

Delete a remote tag:

```bash
git push origin --delete v1.0
```

---

## 19. GitHub Pull Request Workflow

Typical collaborative workflow:

```bash
git clone https://github.com/username/repository.git
cd repository

git switch -c feature-name

# Make changes

git add .
git commit -m "Add new feature"

git push -u origin feature-name
```

Then on GitHub:

1. Open the repository.
2. Select **Compare & pull request**.
3. Choose the base and compare branches.
4. Add a title and description.
5. Create the Pull Request.
6. Request review.
7. Resolve review comments.
8. Merge the Pull Request.

---

## 20. Fork Workflow

For contributing to repositories you do not own:

1. Fork the repository on GitHub.
2. Clone your fork.

```bash
git clone https://github.com/your-username/repository.git
```

3. Add the original repository as upstream.

```bash
git remote add upstream https://github.com/original-owner/repository.git
```

4. Fetch upstream changes.

```bash
git fetch upstream
```

5. Update your main branch.

```bash
git switch main
git merge upstream/main
```

6. Create a feature branch.

```bash
git switch -c feature-name
```

7. Push changes to your fork.

```bash
git push -u origin feature-name
```

8. Open a Pull Request to the original repository.

---

## 21. Clean Untracked Files

Preview untracked files that would be removed:

```bash
git clean -n
```

Remove untracked files:

```bash
git clean -f
```

Remove untracked files and directories:

```bash
git clean -fd
```

> Warning: `git clean` permanently deletes untracked files and folders. Preview first with `-n`.

---

## 22. Git Ignore

Create a `.gitignore` file to prevent unwanted files from being tracked.

Example:

```gitignore
__pycache__/
*.pyc
.env
venv/
node_modules/
.DS_Store
```

Check ignored files:

```bash
git status --ignored
```

---

## 23. Cherry-Pick

Apply a specific commit from another branch:

```bash
git cherry-pick commit-id
```

Continue after resolving conflicts:

```bash
git cherry-pick --continue
```

Abort cherry-pick:

```bash
git cherry-pick --abort
```

---

## 24. GitHub CLI (gh)

Install GitHub CLI separately before using these commands.

Authenticate:

```bash
gh auth login
```

Check authentication:

```bash
gh auth status
```

Create a repository:

```bash
gh repo create
```

Clone a repository:

```bash
gh repo clone username/repository
```

Create a Pull Request:

```bash
gh pr create
```

List Pull Requests:

```bash
gh pr list
```

View a Pull Request:

```bash
gh pr view
```

Checkout a Pull Request locally:

```bash
gh pr checkout 123
```

---

## 25. Common Daily Git Workflow

```bash
# Check current status
git status

# Get the latest changes
git pull origin main

# Create a new branch
git switch -c feature-name

# Make code changes

# Stage the changes
git add .

# Commit the changes
git commit -m "Add feature"

# Push the branch to GitHub
git push -u origin feature-name

# Create a Pull Request on GitHub
```

---

## 26. Quick Reference

| Command | Purpose |
|---|---|
| `git init` | Initialize repository |
| `git clone URL` | Clone repository |
| `git status` | Check status |
| `git add .` | Stage all changes |
| `git commit -m "message"` | Commit changes |
| `git push` | Push changes |
| `git pull` | Pull changes |
| `git fetch` | Fetch remote changes |
| `git branch` | List branches |
| `git switch branch` | Switch branches |
| `git switch -c branch` | Create and switch branch |
| `git merge branch` | Merge branch |
| `git rebase branch` | Rebase current branch |
| `git stash` | Temporarily save changes |
| `git log --oneline` | View commit history |
| `git diff` | Compare changes |
| `git restore file` | Discard unstaged changes |
| `git revert commit` | Revert a commit |
| `git reset` | Move branch pointer / reset changes |
| `git tag` | Manage tags |
| `git rm file` | Remove tracked file |
| `git remote -v` | View remote repositories |
| `git cherry-pick commit` | Apply a specific commit |
| `git clean -n` | Preview untracked cleanup |

---

## Important Notes

- Git is a version control system used to track changes in files.
- GitHub is a cloud platform used to host Git repositories and collaborate with others.
- Always check `git status` before committing.
- Write clear commit messages.
- Create feature branches instead of directly modifying the main branch.
- Pull the latest changes before beginning work.
- Review changes before pushing.
- Never commit passwords, API keys, tokens, or `.env` files.
- Be careful with destructive commands such as `git reset --hard`, `git clean -f`, and force-push.
