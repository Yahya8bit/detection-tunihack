// Tunance mark as inline SVG: the stroke follows currentColor (set a text-* class), the dots and arrowhead stay gold.
export default function LogoMark({ className = "", ...rest }: React.SVGProps<SVGSVGElement>) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="20 70 216 118" role="img" aria-label="Tunance" className={className} {...rest}>
      <path d="M38.1 124.1C21.8 145.0 98.1 219.7 201.2 118.4" fill="none" stroke="currentColor" strokeWidth="24.8" strokeLinecap="round" />
      <rect x="-10.5" y="-10.5" width="21" height="21" rx="3" fill="#E3B24A" transform="translate(99.4 88.3) rotate(45)" />
      <rect x="-10.5" y="-10.5" width="21" height="21" rx="3" fill="#E3B24A" transform="translate(140.2 88.4) rotate(45)" />
      <polygon points="179.8,107.2 225.8,91.6 214.3,138.4" fill="#E3B24A" stroke="#E3B24A" strokeWidth="6" strokeLinejoin="round" />
    </svg>
  );
}
