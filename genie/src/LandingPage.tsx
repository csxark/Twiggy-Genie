import { ArrowRight, ChefHat, Check, ChevronDown, Clock3, MapPin, ShieldCheck, Sparkles, Star, Utensils } from 'lucide-react'
import './landing.css'

const restaurants = [
  { name: 'Chaat Hub 1', cuisine: 'South Indian', city: 'Bengaluru', rating: '4.7', image: 'photo-1546833999-b9f581a1996d' },
  { name: 'Dosa Express 2', cuisine: 'South Indian', city: 'Mumbai', rating: '3.7', image: 'photo-1630383249896-424e482df921' },
  { name: 'Royal Point 3', cuisine: 'Chinese', city: 'Delhi', rating: '4.2', image: 'photo-1563245372-f21724e3856d' },
]

const dishes = [
  { name: 'Mysore Masala Dosa', note: 'Crisp, warm and full of flavour', price: '₹343', image: 'photo-1630383249896-424e482df921' },
  { name: 'Chettinad Chicken', note: 'A rich, peppery South Indian classic', price: '₹286', image: 'photo-1603894584373-5ac82b2ae398' },
  { name: 'Rava Upma', note: 'Comfort food for a slower morning', price: '₹286', image: 'photo-1601050690597-df0568f70950' },
]

const photo = (id: string, width = 900) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${width}&q=85`

export default function LandingPage({ onStart }: { onStart: () => void }) {
  return <main className="landing">
    <header className="landing-nav">
      <a className="landing-brand" href="#home" aria-label="Twiggy Genie home"><span className="landing-mark"><ChefHat size={20} /></span><span>twiggy<span>genie</span></span></a>
      <nav aria-label="Main navigation"><a href="#discover">Discover</a><a href="#how">How it works</a><a href="#trust">Our promise</a></nav>
      <button className="landing-nav-cta" onClick={onStart}>Start ordering <ArrowRight size={15} /></button>
    </header>

    <section className="landing-hero" id="home">
      <div className="landing-hero-copy">
        <div className="landing-eyebrow"><span /> YOUR CRAVING, CONSIDERED</div>
        <h1>A little help<br />finding <em>your kind</em><br />of delicious.</h1>
        <p>Tell Genie what sounds good. It finds dishes that fit your taste, your budget and the way you like to eat.</p>
        <div className="landing-actions"><button className="landing-primary" onClick={onStart}>Find my next meal <ArrowRight size={17} /></button><a className="landing-secondary" href="#how">See how it works <ChevronDown size={15} /></a></div>
        <div className="landing-assurance"><span><ShieldCheck size={15} /> Your preferences come first</span><i /> <span><Clock3 size={15} /> Ready when you are</span></div>
      </div>
      <div className="landing-hero-art" aria-label="A colourful bowl of fresh food" role="img">
        <img src={photo('photo-1546069901-ba9599a7e63c', 1200)} alt="A fresh bowl with greens, grains and vegetables" />
        <div className="hero-note"><span className="hero-note-icon"><Sparkles size={17} /></span><div><small>A GOOD PLACE TO START</small><strong>Fresh, colourful, all yours.</strong></div></div>
        <div className="hero-stamp"><span>GOOD FOOD</span><span>GOOD MOOD</span><span>✳</span></div>
      </div>
      <div className="landing-scroll">SCROLL TO DISCOVER <span /></div>
    </section>

    <section className="landing-discover" id="discover">
      <div className="section-heading"><div><div className="landing-eyebrow">A FEW GOOD STARTING POINTS</div><h2>Something lovely<br /><em>is on the menu.</em></h2></div><p>Browse a little, or tell Genie exactly what you have in mind. Every recommendation is checked against your saved food preferences once you sign in.</p></div>
      <div className="restaurant-grid">{restaurants.map((restaurant, index) => <article className="restaurant-card" key={restaurant.name}>
        <div className="restaurant-photo"><img src={photo(restaurant.image, 720)} alt={`${restaurant.cuisine.split(' · ')[0]} food`} loading="lazy" /><span className="restaurant-number">0{index + 1}</span></div>
        <div className="restaurant-meta"><div><h3>{restaurant.name}</h3><p>{restaurant.cuisine}</p></div><span className="rating"><Star size={13} fill="currentColor" /> {restaurant.rating}</span></div>
        <div className="restaurant-foot"><span><MapPin size={13} /> {restaurant.city}</span><span>Menu preview</span></div>
      </article>)}</div>
      <div className="popular-row"><div className="popular-intro"><span className="popular-icon"><Utensils size={17} /></span><div><strong>Favourites from the menu</strong><small>A little inspiration for your next order</small></div></div>
        <div className="dish-strip">{dishes.map((dish) => <article className="dish-card" key={dish.name}><img src={photo(dish.image, 320)} alt={dish.name} loading="lazy" /><div><strong>{dish.name}</strong><small>{dish.note}</small></div><b>{dish.price}</b></article>)}</div>
      </div>
    </section>

    <section className="landing-how" id="how"><div className="how-photo"><img src={photo('photo-1512621776951-a57141f2eefd', 1000)} alt="A freshly prepared meal on a table" loading="lazy" /><div className="how-photo-caption"><MapPin size={15} /> Made for your city and your table</div></div><div className="how-copy"><div className="landing-eyebrow">A MORE THOUGHTFUL WAY TO ORDER</div><h2>Good choices,<br /><em>made simple.</em></h2><div className="how-steps"><div><span>01</span><p><strong>Tell Genie what you fancy.</strong><small>A craving, a cuisine, a budget, or just “surprise me.”</small></p></div><div><span>02</span><p><strong>Get a shortlist that fits.</strong><small>Your diet, allergies and spending limit shape every suggestion.</small></p></div><div><span>03</span><p><strong>Review before anything happens.</strong><small>See the real cart, price and delivery estimate. You stay in control.</small></p></div></div><button className="landing-primary" onClick={onStart}>Meet your Genie <ArrowRight size={17} /></button></div></section>

    <section className="landing-trust" id="trust"><div className="trust-symbol"><ShieldCheck size={25} /></div><div><div className="landing-eyebrow">YOUR FOOD, YOUR CALL</div><h2>Thoughtful by design.</h2><p>Dietary preferences and allergens are checked by the ordering service. Genie can prepare an order preview, but it only places an order after you approve it.</p></div><div className="trust-points"><span><Check size={15} /> Preferences checked</span><span><Check size={15} /> Clear totals before you decide</span><span><Check size={15} /> Your approval comes first</span></div></section>

    <footer className="landing-footer"><a className="landing-brand" href="#home"><span className="landing-mark"><ChefHat size={18} /></span><span>twiggy<span>genie</span></span></a><span>Good food should feel good.</span><button onClick={onStart}>Start exploring <ArrowRight size={14} /></button></footer>
  </main>
}
