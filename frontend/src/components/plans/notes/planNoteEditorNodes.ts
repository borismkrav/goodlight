import { AutoLinkNode, LinkNode } from "@lexical/link"
import { ListItemNode, ListNode } from "@lexical/list"
import { HeadingNode } from "@lexical/rich-text"
import type { Klass, LexicalNode } from "lexical"

// The kinds of block and text a note can hold: headings, lists and checklists,
// and links. Lexical can only read a saved note whose every node kind is in
// this list, so the editor and the PDF print of a note share it. A kind added
// to the editor but not here would make every note that uses it fail to print.
export const planNoteEditorNodes: Klass<LexicalNode>[] = [HeadingNode, ListNode, ListItemNode, LinkNode, AutoLinkNode]
