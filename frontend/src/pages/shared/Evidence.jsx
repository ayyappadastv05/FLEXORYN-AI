import { ImageOff } from 'lucide-react';
import { useBlobUrl } from '../../hooks/useApi.js';

/** Complaint photos, videos and repair evidence are private, so they load through the signed-in API and never from a public URL. */
export default function Evidence({ path, kind = 'photo', alt = 'Evidence', empty }) {
  const url = useBlobUrl(path);
  if (!path) return empty ?? <p className="flex items-center gap-2 text-xs text-ink-500"><ImageOff className="h-4 w-4" />Nothing attached.</p>;
  if (!url) return <div className="h-24 animate-pulse rounded-xl bg-navy-700/60" aria-label="Loading" />;
  return kind === 'video'
    ? <video src={url} controls preload="metadata" className="max-h-80 w-full rounded-xl border border-navy-600/60 bg-black" />
    : <img src={url} alt={alt} className="max-h-80 rounded-xl border border-navy-600/60 object-contain" />;
}
