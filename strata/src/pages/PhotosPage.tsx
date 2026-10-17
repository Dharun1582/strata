import { ImagePlus, RefreshCw } from "lucide-react";
import { useImportExisting, useMedia } from "../api/hooks";
import { UploadButton } from "../components/Layout";
import { MediaBrowser } from "../components/MediaBrowser";
import { PageHeader } from "../components/PageHeader";

export function PhotosPage() {
  const media = useMedia();
  const sync = useImportExisting();

  return (
    <>
      <PageHeader title="All Media" actions={<UploadButton />} />
      <MediaBrowser
        query={media}
        empty={
          <div className="mx-auto max-w-md px-4 py-24 text-center">
            <ImagePlus className="mx-auto mb-4 text-stone-400" size={40} />
            <h2 className="text-lg font-semibold">Nothing here yet</h2>
            <p className="mt-1 mb-6 text-sm text-stone-600">
              Drag photos and videos anywhere on this page, or use Upload. Already have files in your bucket? Import them.
            </p>
            <div className="flex justify-center gap-2">
              <UploadButton />
              <button className="btn" onClick={() => sync.mutate()} disabled={sync.isPending}>
                <RefreshCw size={16} className={sync.isPending ? "animate-spin" : ""} /> Import from bucket
              </button>
            </div>
            {sync.data && sync.data.count === 0 && (
              <p className="mt-4 text-sm text-stone-500">No photos or videos found in your bucket.</p>
            )}
            {sync.error && <p className="mt-4 text-sm text-red-600">{sync.error.message}</p>}
          </div>
        }
      />
    </>
  );
}
