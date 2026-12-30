export interface SpriteFrameProps {
  src: string;
  alt: string;
  frameWidth: number;
  frameHeight: number;
  frameCount?: number;
  scale?: number;
  className?: string;
}

export function SpriteFrame({
  src,
  alt,
  frameWidth,
  frameHeight,
  frameCount = 1,
  scale = 1,
  className = '',
}: SpriteFrameProps) {
  const displayW = Math.round(frameWidth * scale);
  const displayH = Math.round(frameHeight * scale);
  const sheetW = Math.round(frameWidth * frameCount * scale);

  return (
    <div
      role="img"
      aria-label={alt}
      className={`shrink-0 overflow-hidden bg-no-repeat pixelated ${className}`}
      style={{
        width: `${displayW}px`,
        height: `${displayH}px`,
        backgroundImage: `url("${src}")`,
        backgroundSize: `${sheetW}px ${displayH}px`,
        backgroundPosition: '0 0',
      }}
    />
  );
}
