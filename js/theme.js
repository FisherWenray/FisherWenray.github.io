(function() {
    document.documentElement.setAttribute('data-theme', 'dark');
    try {
        localStorage.setItem('theme', 'dark');
    } catch (error) {
        // The theme still works when storage is unavailable.
    }

    function renderSiteFooter() {
        const footer = document.querySelector('.footer');
        if (!footer) return;

        footer.classList.add('site-footer');
        footer.innerHTML = `
            <div class="footer-main">
                <div class="footer-brand">
                    <a class="footer-name" href="/">文鳐夜飞</a>
                    <p>一个有着人文精神的极客</p>
                </div>
                <nav class="footer-nav" aria-label="页脚导航">
                    <div class="footer-nav-group footer-nav-group--site">
                        <span>站内导航</span>
                        <div class="footer-link-grid">
                            <a href="/software.html">产品</a>
                            <a href="/business.html">服务</a>
                            <a href="/articles.html">Blog</a>
                            <a href="/books.html">书籍</a>
                            <a href="/podcast.html">播客</a>
                            <a href="/video.html">视频</a>
                            <a href="/music.html">音乐</a>
                        </div>
                    </div>
                    <div class="footer-nav-group footer-nav-group--social">
                        <span>找到我</span>
                        <div class="footer-social-links">
                            <a href="/about.html">关于</a>
                            <a href="https://github.com/FisherWenray" target="_blank" rel="noopener">GitHub <span aria-hidden="true">↗</span></a>
                            <a href="https://x.com/wenyaoyefei" target="_blank" rel="noopener">X <span aria-hidden="true">↗</span></a>
                        </div>
                    </div>
                </nav>
            </div>
        `;
    }

    function enhanceTopNav() {
        const navContainer = document.querySelector('.top-nav .nav-container');
        if (!navContainer) return;

        if (!navContainer.querySelector('.nav-brand')) {
            const brand = document.createElement('a');
            brand.className = 'nav-brand';
            brand.href = '/';
            brand.setAttribute('aria-label', '文鳐夜飞 首页');
            brand.innerHTML = '<span class="nav-brand-name">文鳐夜飞</span><span class="nav-brand-en" aria-hidden="true">WENYAO YEFEI</span>';
            navContainer.insertBefore(brand, navContainer.firstChild);
        }

        const topNav = document.querySelector('.top-nav');
        if (topNav) {
            const syncScroll = () => {
                topNav.classList.toggle('is-scrolled', window.scrollY > 12);
            };
            syncScroll();
            window.addEventListener('scroll', syncScroll, { passive: true });
        }
    }

    document.addEventListener('DOMContentLoaded', function() {
        enhanceTopNav();
        renderSiteFooter();
    });

    window.toggleMobileMenu = function() {
        const navLinks = document.getElementById('navLinks');
        if (navLinks) {
            navLinks.classList.toggle('active');
        }
    };
})();
