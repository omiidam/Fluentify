/* ---- mounting the reading section into the page --------------------------
 * Three panels and their paging frame, owned outright (the Grammar pattern):
 * the reading strategies (#rdpanel / #rdbody), the mini stories
 * (#stpanel / #stbody), the book shelf (#bpanel / #bbooks), and the Book
 * frame that pages all of them. The panel markup, ids, classes, CSS,
 * storage keys and data shapes are unchanged; the Python blocks are gone.
 *
 * The page still reaches all three through the old bridges, installed here
 * exactly once: window.Reading (the panel hook: mount, load, open,
 * renderList), window.Stories (Home and the level check: mount, load,
 * openLevel, openStory, catalog, progress) and window.Books (a class
 * instance, for Books.load). The frame boots the way the page booted it:
 * once, after the bundle runs, and only for adults (its boot checks the
 * kids flag through the ports).
 *
 * The doors into the page arrive through the reading ports: the one cached
 * JSON reader, the panel switcher, the header search wiring, the speech
 * engine, the kids flag, and the Grammar bridge — resolved lazily, because
 * Grammar mounts in the same bundle and reads window.Grammar at story-open
 * time, not here.
 */
import { createBook, type BookApi } from './Book';
import { BooksModule, type BooksApi } from './Books';
import { createReading, type ReadingApi } from './Reading';
import { createStories, type StoriesApi } from './Stories';
import type { ReadingPorts } from './types';

export type { BookApi, BooksApi, ReadingApi, StoriesApi };

export interface ReadingSectionApi {
  reading: ReadingApi;
  stories: StoriesApi;
  books: BooksApi;
  book: BookApi;
}

export function mountReading(
  win: Window,
  ports: ReadingPorts,
): ReadingSectionApi {
  const reading = createReading(ports);
  const stories = createStories(ports);
  const books = new BooksModule(ports);
  const book = createBook(ports);

  const w = win as unknown as {
    Reading?: ReadingApi;
    Stories?: StoriesApi;
    Books?: BooksApi;
    Book?: BookApi;
  };
  w.Reading = reading;
  w.Stories = stories;
  // The old Books was a plain object holding data/bookId/lesson plus its
  // methods; the class instance keeps that shape (same fields, same load).
  w.Books = books;
  w.Book = book;

  book.boot();
  return { reading, stories, books, book };
}
