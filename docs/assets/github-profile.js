const el = id => document.getElementById(id);
const display = (id, value) => { el(id).textContent = value ?? '—'; };
let busy = false;
async function refresh() {
  if (busy || document.hidden) return;
  busy = true;
  try {
    const [profile,repository]=await Promise.all(['https://api.github.com/users/RichWOkello','https://api.github.com/repos/RichWOkello/Kelmarsh_Digital_Twin'].map(async url=>{const r=await fetch(url,{signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error('GitHub API unavailable');return r.json();}));
    const d={profile,repository,status:'current',fetched_at:new Date().toISOString()};
    display('ghRepos', d.profile?.public_repos);
    display('ghStars', d.repository?.stargazers_count);
    display('ghForks', d.repository?.forks_count);
    display('ghLanguage', d.repository?.language);
    el('ghBio').textContent = d.profile?.bio || '';
    const avatar = el('ghAvatar');
    if (d.profile?.avatar_url) { avatar.src = d.profile.avatar_url; avatar.hidden = false; }
    else { avatar.hidden = true; avatar.removeAttribute('src'); }
    el('ghStatus').textContent = d.status === 'current' ? 'Public GitHub data · cached for 15 minutes' : 'Some public GitHub data is unavailable. Links remain available.';
    el('ghUpdated').textContent = d.repository?.pushed_at ? `Last repository push: ${d.repository.pushed_at} · Checked: ${d.fetched_at}` : `Checked: ${d.fetched_at} · Last push unavailable`;
  } catch {
    for (const id of ['ghRepos','ghStars','ghForks','ghLanguage']) display(id, null);
    el('ghStatus').textContent = 'GitHub data unavailable. Profile and repository links remain available.';
    el('ghUpdated').textContent = '';
  } finally { busy = false; }
}
const panel = el('creatorPanel');
if (panel) {
  let started = false;
  const observer = new IntersectionObserver(entries => {
    if (!started && entries.some(e => e.isIntersecting)) {
      started = true; refresh(); setInterval(refresh, 900000); observer.disconnect();
    }
  });
  observer.observe(panel);
  document.addEventListener('visibilitychange', () => { if (started && !document.hidden) refresh(); });
}
