CREATE TABLE book (
	id INTEGER NOT NULL, 
	slug VARCHAR NOT NULL, 
	title VARCHAR NOT NULL, 
	author VARCHAR NOT NULL, 
	theme VARCHAR NOT NULL, 
	seed INTEGER NOT NULL, 
	page_count INTEGER NOT NULL, 
	grid_size INTEGER NOT NULL, 
	human_only BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_book_slug ON book (slug);
CREATE TABLE contentitem (
	id INTEGER NOT NULL, 
	book_id INTEGER NOT NULL, 
	kind VARCHAR NOT NULL, 
	category VARCHAR NOT NULL, 
	position INTEGER NOT NULL, 
	subtheme VARCHAR NOT NULL, 
	subtheme_key VARCHAR NOT NULL, 
	value JSON, 
	PRIMARY KEY (id), 
	UNIQUE (book_id, subtheme_key), 
	FOREIGN KEY(book_id) REFERENCES book (id)
);
CREATE INDEX ix_contentitem_book_id ON contentitem (book_id);
CREATE TABLE provenanceevent (
	id INTEGER NOT NULL, 
	content_item_id INTEGER NOT NULL, 
	source VARCHAR NOT NULL, 
	model VARCHAR, 
	template_id VARCHAR, 
	template_hash VARCHAR, 
	prompt_hash VARCHAR, 
	prompt VARCHAR, 
	raw_reply VARCHAR, 
	diff JSON, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(content_item_id) REFERENCES contentitem (id)
);
CREATE INDEX ix_provenanceevent_content_item_id ON provenanceevent (content_item_id);
CREATE TRIGGER provenance_no_update
        BEFORE UPDATE ON provenanceevent
        BEGIN SELECT RAISE(ABORT, 'provenance log is append-only'); END;
CREATE TRIGGER provenance_no_delete
        BEFORE DELETE ON provenanceevent
        BEGIN SELECT RAISE(ABORT, 'provenance log is append-only'); END;
PRAGMA user_version = 1;
