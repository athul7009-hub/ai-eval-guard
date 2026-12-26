interface ExplainerBannerProps {
  what: string;
  why: string;
  takeaway: string;
}

export function ExplainerBanner({ what, why, takeaway }: ExplainerBannerProps) {
  return (
    <div className="explainer" role="note" aria-label="Presenter Talking Points">
      <div>
        <div className="explainer-item-label">What This Shows</div>
        <div className="explainer-item-text">{what}</div>
      </div>
      <div>
        <div className="explainer-item-label">Why It Matters</div>
        <div className="explainer-item-text">{why}</div>
      </div>
      <div>
        <div className="explainer-item-label">Key Talking Point</div>
        <div className="explainer-item-text">{takeaway}</div>
      </div>
    </div>
  );
}
