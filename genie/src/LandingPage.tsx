import {
  ArrowRight, ArrowUpRight, Check, ChevronDown, Clock3, Compass,
  RotateCw, ShieldCheck, Sparkles, Utensils,
} from 'lucide-react'
import { heroDining, cuisineSouth, cuisineNorth, cuisineTable, cuisineBiryani, cuisineHealthy } from './assets/cuisineImages'
import SpotlightCard from './components/react-bits/SpotlightCard'
import ShinyText from './components/react-bits/ShinyText'
import Magnet from './components/react-bits/Magnet'
import TiltedCard from './components/react-bits/TiltedCard'
import {
  ParallaxDepth,
  ScrollProgressRail,
  ScrollReveal3D,
  ScrollRibbon,
  Tilt3DCard,
} from './components/dining/ScrollMotion'
import './landing.css'

// Editorial culinary inspiration photography — clearly distinct from live catalogue records loaded after sign-in.
const cuisineStories = [
  { title: 'Crisp South Indian', subtitle: 'Dosai, sambar & fresh coconut chutneys', tag: 'Morning & Tiffin', image: cuisineSouth, alt: 'Crisp Mysore masala dosa with chutneys and sambar on warm ceramic stoneware' },
  { title: 'Modern North Indian', subtitle: 'Slow-simmered curries, jeera rice & charred naan', tag: 'Dinner Classics', image: cuisineNorth, alt: 'Artisanal paneer butter masala, jeera rice, and blistered naan in terracotta tableware' },
  { title: 'Asian Bistro Plates', subtitle: 'Hand-folded dumplings & fragrant herb noodles', tag: 'Evening Cravings', image: cuisineTable, alt: 'Steamed and pan-seared dumplings with herb noodle bowl on sunlit oak dining table' },
]

const curatedPlates = [
  { name: 'Saffron Veg Biryani', note: 'Slow-cooked in a matte clay handi with cool raita', image: cuisineBiryani },
  { name: 'Artisan Grain Thali', note: 'Roasted tandoori greens, chickpeas & mint drizzle', image: cuisineHealthy },
  { name: 'Paneer & Jeera Rice', note: 'Balanced warmth for an unhurried dinner', image: cuisineNorth },
]

const steps = [
  { num: '01', title: 'Tell Genie what you crave', copy: 'A cuisine, a mood, a dietary need, or a strict budget — just ask naturally.' },
  { num: '02', title: 'Discover food that fits', copy: 'Every suggestion is checked against your saved diet, allergens and city before you see it.' },
  { num: '03', title: 'Compare menus side by side', copy: 'Weigh prices, ratings and delivery windows with clear evidence for why each place fits.' },
  { num: '04', title: 'Order with confidence', copy: 'Review the exact total and approve every step before anything is placed.' },
]

const ribbonItems = [
  'Dietary safe by default',
  'Allergen-checked menus',
  'Budget-aware suggestions',
  'Side-by-side comparison',
  'Explicit approval before ordering',
  'Extra check above ₹2,000',
]

export default function LandingPage({ onStart }: { onStart: () => void }) {
  return (
    <main className="landing">
      <header className="landing-nav">
        <a className="landing-brand" href="#home" aria-label="Twiggy Genie home">
          <span className="landing-mark"><Utensils size={16} /></span>
          <span>twiggy<span className="landing-brand-italic">genie</span></span>
        </a>
        <nav aria-label="Main navigation">
          <a href="#discover">Discover</a>
          <a href="#how">How it works</a>
          <a href="#trust">Our experience</a>
        </nav>
        <div className="landing-nav-actions">
          <button type="button" className="landing-signin" onClick={onStart}>Sign in</button>
          <button type="button" className="landing-nav-cta" onClick={onStart}>Start ordering <ArrowRight size={14} /></button>
        </div>
        <ScrollProgressRail />
      </header>

      <section className="landing-hero" id="home">
        <ScrollReveal3D variant="left" immediate className="landing-hero-copy">
          <div className="landing-eyebrow">
            <span className="eyebrow-rule" />
            <ShinyText
              text="YOUR PERSONAL DINING CONCIERGE"
              color="#766f62"
              shineColor="#d94e28"
              speed={4.5}
              delay={1.2}
            />
          </div>
          <h1>Good food<br />deserves a<br /><em>better way.</em></h1>
          <p>Tell Genie what you’re craving. Discover restaurants and dishes that match your taste, preferences and budget — with calm clarity at every step.</p>
          <div className="landing-actions">
            <Magnet padding={40} magnetStrength={4} maxOffset={7}>
              <button type="button" className="landing-primary" onClick={onStart}>
                Find something delicious <ArrowRight size={16} />
              </button>
            </Magnet>
            <a className="landing-secondary" href="#how">How it works <ChevronDown size={15} /></a>
          </div>
          <div className="landing-assurance">
            <span><ShieldCheck size={15} /> Dietary &amp; allergen checks built in</span>
            <i aria-hidden="true" />
            <span><Clock3 size={15} /> Explicit approval before placing</span>
          </div>
        </ScrollReveal3D>

        <ParallaxDepth speed={0.14} rotateX={2.5} className="landing-hero-3d">
          <TiltedCard
            imageSrc={heroDining}
            altText="A sunlit modern Indian dining spread with saffron pulao, dal makhani, garlic naan, mini masala dosas, and fresh chutneys"
            containerHeight="100%"
            containerWidth="100%"
            imageHeight="100%"
            imageWidth="100%"
            radius="18px"
            perspective={1200}
            rotateAmplitude={10}
            scaleOnHover={1.03}
            glare={0.45}
            glareColor="#fff2db"
            shadow={0.35}
            parallax={14}
            floating
            intro
            flipOnClick
            displayOverlayContent
            overlayDepth={28}
            showTooltip={false}
            className="hero-tilted-frame"
            overlayContent={
              <div className="hero-overlay-layer">
                <div className="hero-stamp" aria-hidden="true">
                  <span>CRAFTED</span>
                  <span>WITH CARE</span>
                  <Compass size={14} />
                </div>
                <div className="hero-concierge-card">
                  <span className="hero-concierge-icon"><Sparkles size={16} /></span>
                  <div>
                    <small>CONCIERGE NOTE</small>
                    <strong>“Vegetarian under ₹400, no peanuts.”</strong>
                    <span>Matched against live city menus &amp; allergens.</span>
                  </div>
                </div>
                <span className="hero-flip-hint"><RotateCw size={11} /> Click to peek</span>
              </div>
            }
            backContent={
              <div className="hero-card-back">
                <div className="landing-eyebrow"><span className="eyebrow-rule" /> BEHIND EVERY SUGGESTION</div>
                <h3>Every plate is verified before it reaches you.</h3>
                <ul>
                  <li><Check size={14} /> Filtered by your saved diet &amp; allergens</li>
                  <li><Check size={14} /> Unknown safety metadata is excluded</li>
                  <li><Check size={14} /> Live prices &amp; delivery estimates from your city</li>
                  <li><Check size={14} /> Separate confirmation before placing any order</li>
                </ul>
                <span className="hero-flip-hint back"><RotateCw size={11} /> Click to flip back</span>
              </div>
            }
          />
        </ParallaxDepth>
      </section>

      <ScrollRibbon items={ribbonItems} />

      <section className="landing-discover" id="discover">
        <ScrollReveal3D variant="tilt-up" className="section-heading">
          <div>
            <div className="landing-eyebrow"><span className="eyebrow-rule" /> CURATED INSPIRATION</div>
            <h2>A table worth<br /><em>looking forward to.</em></h2>
          </div>
          <p>Sign in to explore live restaurants and real-time menus tailored to your city, diet, allergens and spending limit.</p>
        </ScrollReveal3D>

        <div className="cuisine-grid">
          {cuisineStories.map((story, index) => (
            <ScrollReveal3D key={story.title} variant="tilt-up" delay={index * 110}>
              <Tilt3DCard maxTilt={5} showGlare={false} className="h-full">
                <SpotlightCard
                  theme="light"
                  spotlightColor="#d94e28"
                  intensity={0.14}
                  borderGlow={0.42}
                  className="cuisine-spotlight"
                >
                  <article className="cuisine-card">
                    <div className="cuisine-photo">
                      <img src={story.image} alt={story.alt} loading="lazy" decoding="async" width={800} height={600} />
                      <span className="cuisine-tag">{story.tag}</span>
                      <span className="cuisine-index">0{index + 1}</span>
                    </div>
                    <div className="cuisine-meta">
                      <div>
                        <h3>{story.title}</h3>
                        <p>{story.subtitle}</p>
                      </div>
                      <button type="button" className="cuisine-explore" onClick={onStart} aria-label={`Explore ${story.title}`}>
                        <ArrowUpRight size={16} />
                      </button>
                    </div>
                  </article>
                </SpotlightCard>
              </Tilt3DCard>
            </ScrollReveal3D>
          ))}
        </div>

        <ScrollReveal3D variant="scale" delay={120} className="popular-row">
          <div className="popular-intro">
            <span className="popular-icon"><Utensils size={16} /></span>
            <div>
              <strong>Editorial plate inspiration</strong>
              <small>Live dishes &amp; pricing appear after sign-in</small>
            </div>
          </div>
          <div className="dish-strip">
            {curatedPlates.map((plate, idx) => (
              <ScrollReveal3D key={plate.name} variant="tilt-up" delay={idx * 60}>
                <Tilt3DCard maxTilt={4}>
                  <article className="dish-card">
                    <img src={plate.image} alt={plate.name} loading="lazy" decoding="async" width={120} height={90} />
                    <div>
                      <strong>{plate.name}</strong>
                      <small>{plate.note}</small>
                    </div>
                  </article>
                </Tilt3DCard>
              </ScrollReveal3D>
            ))}
          </div>
        </ScrollReveal3D>
      </section>

      <section className="landing-how" id="how">
        <ParallaxDepth speed={0.18} rotateX={3} rotateZ={-1} className="how-photo-wrap">
          <ScrollReveal3D variant="left" className="how-photo">
            <img src={cuisineBiryani} alt="Hyderabadi vegetable biryani in a dark stoneware handi with cucumber raita" loading="lazy" decoding="async" width={900} height={675} />
            <div className="how-photo-caption"><ShieldCheck size={15} /> Checked against your saved profile every time</div>
          </ScrollReveal3D>
        </ParallaxDepth>
        <div className="how-copy">
          <ScrollReveal3D variant="right">
            <div className="landing-eyebrow"><span className="eyebrow-rule" /> HOW GENIE WORKS</div>
            <h2>Thoughtful choices,<br /><em>effortlessly guided.</em></h2>
          </ScrollReveal3D>
          <div className="how-steps">
            {steps.map((step, idx) => (
              <ScrollReveal3D key={step.num} variant="right" delay={idx * 90} className="how-step">
                <span>{step.num}</span>
                <p>
                  <strong>{step.title}</strong>
                  <small>{step.copy}</small>
                </p>
              </ScrollReveal3D>
            ))}
          </div>
          <ScrollReveal3D variant="tilt-up" delay={260}>
            <Magnet padding={34} magnetStrength={4} maxOffset={6}>
              <button type="button" className="landing-primary" onClick={onStart}>
                Open your dining concierge <ArrowRight size={16} />
              </button>
            </Magnet>
          </ScrollReveal3D>
        </div>
      </section>

      <section className="landing-trust" id="trust">
        <ScrollReveal3D variant="flip">
          <SpotlightCard
            theme="light"
            spotlightColor="#486b51"
            intensity={0.14}
            borderGlow={0.38}
            className="trust-spotlight"
          >
            <div className="trust-inner">
              <div className="trust-symbol"><ShieldCheck size={24} /></div>
              <div>
                <div className="landing-eyebrow"><span className="eyebrow-rule" /> TRUST &amp; INTELLIGENT DISCOVERY</div>
                <h2>Calm, transparent, and always your call.</h2>
                <p>Saved dietary preferences and allergen exclusions guide every recommendation and cart check. Genie explains why an option fits, suggests thoughtful alternatives when constraints are tight, and never places an order without your explicit approval.</p>
              </div>
              <div className="trust-points">
                <span><Check size={15} /> Dietary &amp; allergen checks</span>
                <span><Check size={15} /> Budget-aware alternatives</span>
                <span><Check size={15} /> Clear totals before approval</span>
                <span><Check size={15} /> Extra check above ₹2,000</span>
              </div>
            </div>
          </SpotlightCard>
        </ScrollReveal3D>
      </section>

      <footer className="landing-footer">
        <a className="landing-brand" href="#home">
          <span className="landing-mark"><Utensils size={15} /></span>
          <span>twiggy<span className="landing-brand-italic">genie</span></span>
        </a>
        <div className="landing-footer-links">
          <a href="#discover">Discover</a>
          <a href="#how">How it works</a>
          <a href="#trust">Our experience</a>
        </div>
        <button type="button" className="landing-nav-cta" onClick={onStart}>Start ordering <ArrowRight size={13} /></button>
      </footer>
    </main>
  )
}
