"use client";
import { useUI } from "@/components/language";
import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { changeBookmark } from "@/app/knowledge/actions";
import type { Paper } from "@/lib/api";
export function BookmarkEditor({ item }: { item: Paper }) {
  const tr = useUI();
  const [message, submit, pending] = useActionState(
    changeBookmark.bind(null, item.id),
    "",
  );
  return (
    <section className="panel article-body">
      <h2>{tr("Knowledge collection")}</h2>
      <form action={submit} className="bookmark-form">
        {item.saved && (
          <>
            <label>
              {tr("Research notes")}{" "}
              <textarea
                name="note"
                defaultValue={item.note ?? ""}
                maxLength={12000}
                rows={4}
              />
            </label>
            <label>
              {tr("Tags, separated by commas")}{" "}
              <input name="tags" defaultValue={item.tags?.join(", ") ?? ""} />
            </label>
          </>
        )}
        <div>
          <Button
            disabled={pending}
            name="action"
            value={item.saved ? "edit" : "save"}
          >
            {item.saved ? tr("Save notes") : tr("Save to collection")}
          </Button>
          {item.saved && (
            <Button
              variant="ghost"
              disabled={pending}
              name="action"
              value="remove"
            >
              {tr("Remove from collection")}{" "}
            </Button>
          )}
        </div>
        <span role="status">{tr(message)}</span>
      </form>
    </section>
  );
}
