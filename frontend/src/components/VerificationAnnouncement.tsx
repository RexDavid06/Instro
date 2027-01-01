import {BadgeCheck,Sparkles} from 'lucide-react';

export function VerificationAnnouncement({variant='dashboard'}:{variant?:'dashboard'|'profile'}){
  return <section className={`verification-announcement verification-${variant}`} aria-label="Instro Verification">
    <div className="verification-art" aria-hidden="true">
      <span className="verification-ring"/>
      <span className="verification-ring verification-ring-inner"/>
      <span className="verification-badge"><BadgeCheck size={34}/></span>
      <span className="verification-spark verification-spark-a"><Sparkles size={15}/></span>
      <span className="verification-spark verification-spark-b"><Sparkles size={11}/></span>
    </div>
    <div className="verification-copy">
      <div className="verification-topline">
        <span className="eyebrow">INSTRO VERIFICATION</span>
        <span className="coming-soon-badge">Coming Soon</span>
      </div>
      <h2>Get Verified on Instro</h2>
      <p>Verification will help clients identify musicians who have completed Instro's verification process.</p>
      <small>Verification plans and pricing will be announced soon.</small>
    </div>
  </section>;
}
