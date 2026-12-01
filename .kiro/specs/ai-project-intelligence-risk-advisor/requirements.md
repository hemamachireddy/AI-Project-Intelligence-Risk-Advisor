# Requirements Document

## Introduction

The AI Project Intelligence & Risk Advisor is an AI-powered platform that enables users to upload project-related documents (project proposals, SRS documents, meeting notes, progress reports, task lists) and process them into a unified knowledge base using Retrieval-Augmented Generation (RAG). Milestone 1 covers the foundational document ingestion module, RAG pipeline (chunking, embedding, vector indexing), a professional enterprise dashboard UI, and architecture documentation. Future milestones will add multi-agent AI capabilities for risk detection, scope extraction, and project health scoring.

---

## Glossary

- **System**: The AI Project Intelligence & Risk Advisor platform as a whole.
- **Document_Ingestion_Module**: The subsystem responsible for accepting, validating, and extracting text from uploaded documents.
- **RAG_Pipeline**: The Retrieval-Augmented Generation pipeline comprising chunking, embedding generation, and vector store indexing.
- **Chunker**: The component within the RAG_Pipeline that splits extracted text into overlapping chunks.
- **Embedding_Generator**: The component within the RAG_Pipeline that converts text chunks into numerical vector embeddings using Sentence Transformers.
- **Vector_Store**: The FAISS-based component that stores embeddings and their associated metadata for retrieval.
- **Dashboard**: The professional enterprise web UI served by the Flask application.
- **Supported_Format**: One of the four accepted file types: PDF, DOCX, CSV, or TXT.
- **Document_Record**: The structured output of document ingestion containing Document ID, original filename, file type, extracted text, upload timestamp, and processing status.
- **Chunk**: A contiguous segment of extracted text with associated metadata (Document ID, source filename, chunk index).
- **Embedding**: A fixed-length numerical vector representation of a Chunk produced by the Embedding_Generator.
- **Index**: The persisted FAISS vector index stored on the local filesystem.
- **Agent**: A future AI component documented in architecture materials but not implemented in Milestone 1.
- **ARCHITECTURE.md**: The markdown file documenting system architecture, data models, and future agent design.

---

## Requirements

### Requirement 1: Document Upload and Validation

**User Story:** As a project manager, I want to upload one or more project documents to the platform, so that the system can process them into a knowledge base.

#### Acceptance Criteria

1. WHEN a user submits one or more files via the upload endpoint, THE Document_Ingestion_Module SHALL accept multiple files in a single request.
2. WHEN a submitted file has an extension other than `.pdf`, `.docx`, `.csv`, or `.txt`, THEN THE Document_Ingestion_Module SHALL reject that file and return a descriptive error message identifying the filename and the unsupported extension.
3. WHEN a submitted file exceeds 50 MB, THEN THE Document_Ingestion_Module SHALL reject that file and return a descriptive error message stating the file size limit.
4. WHEN a submitted file has an accepted extension and is within the size limit, THE Document_Ingestion_Module SHALL save the file to the configured uploads folder using a secure sanitised filename.
5. WHEN two files with the same sanitised filename are uploaded, THE Document_Ingestion_Module SHALL store both files without overwriting existing files, by appending a unique identifier to the later filename.
6. WHEN a file is saved successfully, THE Document_Ingestion_Module SHALL assign a unique Document ID and record the original filename, file type, upload timestamp, and an initial processing status of `pending`.

---

### Requirement 2: Text Extraction

**User Story:** As a developer, I want the system to extract text from each supported document type, so that the content is available for downstream RAG processing.

#### Acceptance Criteria

1. WHEN a saved PDF file is processed, THE Document_Ingestion_Module SHALL extract all readable text from every page using PyPDF and store it in the Document_Record.
2. WHEN a saved DOCX file is processed, THE Document_Ingestion_Module SHALL extract all paragraph text from the document using python-docx and store it in the Document_Record.
3. WHEN a saved CSV file is processed, THE Document_Ingestion_Module SHALL read all rows and columns using Pandas and store a text representation of the content in the Document_Record.
4. WHEN a saved TXT file is processed, THE Document_Ingestion_Module SHALL read the full file content using UTF-8 encoding and store it in the Document_Record.
5. WHEN a document file is empty or yields no extractable text after processing, THEN THE Document_Ingestion_Module SHALL set the Document_Record processing status to `failed` and record a descriptive error message indicating an empty document.
6. WHEN any extraction operation raises an exception, THEN THE Document_Ingestion_Module SHALL set the Document_Record processing status to `failed`, log the exception details, and return a descriptive error message to the caller without crashing the application.
7. WHEN text extraction completes successfully, THE Document_Ingestion_Module SHALL set the Document_Record processing status to `completed`.

---

### Requirement 3: Document Data Model

**User Story:** As a developer, I want each processed document to be represented as a structured record, so that all downstream components have a consistent interface for document data.

#### Acceptance Criteria

1. THE Document_Ingestion_Module SHALL produce a Document_Record for every successfully ingested file containing: Document ID, original filename, file type, extracted text, upload timestamp in ISO 8601 format, and processing status.
2. THE Document_Ingestion_Module SHALL assign a Document ID that is unique across all documents ingested within a single application session.
3. THE Document_Ingestion_Module SHALL preserve the original filename in the Document_Record regardless of any sanitisation applied to the saved file on disk.

---

### Requirement 4: Text Chunking

**User Story:** As a developer, I want extracted document text to be split into overlapping chunks with configurable parameters, so that the RAG pipeline can embed and index manageable text segments.

#### Acceptance Criteria

1. WHEN the Chunker processes a Document_Record with non-empty extracted text, THE Chunker SHALL split the text into Chunks where each Chunk contains at most `chunk_size` characters, using a configurable `chunk_size` with a default of 500 characters.
2. WHEN producing consecutive Chunks from a document, THE Chunker SHALL apply a configurable overlap of `chunk_overlap` characters between adjacent Chunks, with a default overlap of 50 characters.
3. THE Chunker SHALL attach the source Document ID and original filename as metadata to every Chunk it produces.
4. THE Chunker SHALL assign a zero-based integer chunk index to each Chunk within a document, incrementing by one for each successive Chunk.
5. WHEN the Chunker produces output for any document, THE Chunker SHALL return zero empty Chunks (every Chunk SHALL contain at least one non-whitespace character).
6. WHEN the extracted text of a Document_Record is empty, THEN THE Chunker SHALL return an empty list of Chunks for that document without raising an exception.
7. FOR ALL Document_Records, the concatenation of all non-overlapping segments of Chunks produced by the Chunker SHALL cover the full extracted text of the document (no content is silently dropped).

---

### Requirement 5: Embedding Generation

**User Story:** As a developer, I want each text chunk to be converted into a numerical embedding vector, so that semantic similarity search can be performed in the vector store.

#### Acceptance Criteria

1. WHEN the Embedding_Generator processes a list of Chunks, THE Embedding_Generator SHALL produce one Embedding per Chunk using a Sentence Transformers model.
2. THE Embedding_Generator SHALL use the `all-MiniLM-L6-v2` Sentence Transformers model as the default embedding model.
3. WHEN the Embedding_Generator produces Embeddings for a batch of Chunks, THE Embedding_Generator SHALL return Embeddings in the same order as the input Chunks.
4. WHEN the Embedding_Generator receives an empty list of Chunks, THE Embedding_Generator SHALL return an empty list of Embeddings without raising an exception.
5. WHEN the Sentence Transformers model raises an exception during encoding, THEN THE Embedding_Generator SHALL propagate a descriptive error indicating which batch failed and log the exception details.
6. FOR ALL non-empty Chunk inputs, the Embedding produced for a given Chunk text SHALL have the same fixed vector dimension as all other Embeddings produced by the same model instance (dimension consistency property).

---

### Requirement 6: Vector Store Indexing

**User Story:** As a developer, I want embeddings and their metadata to be stored in a FAISS index, so that documents can be retrieved by semantic similarity in future RAG queries.

#### Acceptance Criteria

1. WHEN the Vector_Store is initialised with no existing Index on disk, THE Vector_Store SHALL create a new empty FAISS flat index compatible with the embedding dimension of the configured Embedding_Generator model.
2. WHEN new Embeddings and their associated Chunk metadata are added to the Vector_Store, THE Vector_Store SHALL insert all provided Embeddings into the FAISS index and store the corresponding metadata in an accessible mapping.
3. WHEN the Vector_Store is instructed to persist, THE Vector_Store SHALL save the FAISS index and metadata mapping to the configured local directory path.
4. WHEN the Vector_Store is initialised and a saved Index exists at the configured local directory path, THE Vector_Store SHALL load the existing FAISS index and metadata mapping from that path.
5. WHEN an empty list of Embeddings is added to the Vector_Store, THE Vector_Store SHALL leave the existing index unchanged and return without raising an exception.
6. WHEN any FAISS operation raises an exception, THEN THE Vector_Store SHALL propagate a descriptive error message and log the exception details without corrupting the persisted index on disk.
7. FOR ALL sequences of add-then-save-then-load operations on the Vector_Store, the number of vectors in the loaded Index SHALL equal the number of vectors in the Index before saving (round-trip persistence property).

---

### Requirement 7: End-to-End Ingestion Workflow

**User Story:** As a project manager, I want to upload a document and have it automatically processed through the full pipeline, so that its content is indexed and ready for retrieval without manual intervention.

#### Acceptance Criteria

1. WHEN a user uploads a valid document file, THE System SHALL execute the full pipeline — Document_Ingestion_Module extraction → Chunker → Embedding_Generator → Vector_Store indexing — in that order without requiring additional user input.
2. WHEN the full pipeline completes successfully for a document, THE System SHALL update the Document_Record processing status to `completed` and return the Document ID, chunk count, and vector count to the caller.
3. WHEN any stage of the pipeline raises an exception, THEN THE System SHALL halt further pipeline processing for that document, set the Document_Record processing status to `failed`, and return a descriptive error message identifying the failed stage.
4. WHEN multiple documents are uploaded in a single request, THE System SHALL process each document independently so that a failure in one document does not prevent processing of the remaining documents.

---

### Requirement 8: Professional Enterprise Dashboard

**User Story:** As a project manager, I want a professional web dashboard to upload documents and monitor processing status, so that I can manage the knowledge base through a clear visual interface.

#### Acceptance Criteria

1. THE Dashboard SHALL be served by the Flask application as a single-page HTML interface using vanilla HTML, CSS, and JavaScript without any server-side rendering framework other than Flask.
2. THE Dashboard SHALL present a dark navy-blue sidebar navigation containing links to the following sections: Dashboard Overview, Document Upload, Project Scope, Risk Analysis, Blocker Tracking, and AI Assistant.
3. THE Dashboard SHALL display a white or light-grey content area with professional blue accent colours for interactive elements.
4. THE Dashboard SHALL present a responsive layout that remains usable on viewport widths from 320 px to 1920 px.
5. WHEN the Dashboard Overview section is active, THE Dashboard SHALL display the following metrics sourced from live backend data: total uploaded document count, list of supported formats, per-document processing status, total extracted chunk count, and vector indexing status.
6. THE Dashboard SHALL NOT display fabricated analysis results, placeholder statistics, or hard-coded numerical values in the Dashboard Overview metrics.
7. WHEN the Document Upload section is active, THE Dashboard SHALL display a functional file upload form that allows the user to select multiple files and submit them to the backend ingestion endpoint.
8. WHEN the Project Scope, Risk Analysis, Blocker Tracking, or AI Assistant section is active, THE Dashboard SHALL display a clearly labelled placeholder panel indicating the feature is planned for a future milestone.
9. WHEN the backend returns an error response for a document upload, THE Dashboard SHALL display the error message to the user within the Document Upload section without navigating away from the page.
10. WHEN the backend returns a success response for a document upload, THE Dashboard SHALL refresh the Dashboard Overview metrics to reflect the newly processed documents.

---

### Requirement 9: Security and Input Handling

**User Story:** As a system administrator, I want all file inputs and configuration to be handled securely, so that the platform is protected against common file-upload vulnerabilities.

#### Acceptance Criteria

1. THE Document_Ingestion_Module SHALL sanitise every uploaded filename using a secure filename utility (such as Werkzeug's `secure_filename`) before writing any file to disk.
2. THE System SHALL validate file type by inspecting the file extension only against the Supported_Format allowlist; files with extensions not on the allowlist SHALL be rejected before any content is read.
3. THE System SHALL read all sensitive configuration values (future API keys, model paths, storage paths) from environment variables or a `.env` file and SHALL NOT hardcode any such values in source code.
4. WHEN the application starts, THE System SHALL create the uploads and processed data directories if they do not already exist, without raising an exception if they already exist.

---

### Requirement 10: Architecture Documentation

**User Story:** As a technical architect, I want a comprehensive ARCHITECTURE.md file, so that the system design, data models, and future agent roles are clearly documented for stakeholders and future developers.

#### Acceptance Criteria

1. THE System SHALL include an `ARCHITECTURE.md` file at the project root containing the following sections: Project Overview, System Architecture, Technology Stack, Document Ingestion Workflow, RAG Architecture, Chunking Process, Embedding Generation, Vector DB Indexing, Document Data Model, and Future Multi-Agent Architecture.
2. THE `ARCHITECTURE.md` SHALL include at least one Mermaid diagram illustrating the end-to-end system architecture or ingestion workflow.
3. THE `ARCHITECTURE.md` SHALL document the design and intended role of each of the following future Agents without implementing them: Scope & Deliverable Extraction Agent, Risk Detection & Delivery Forecasting Agent, Blocker & Action Item Identification Agent, Documentation Generation Agent, and Project Health Scoring Module.
4. THE System SHALL include an `agents/agent_design.md` file that expands on the future agent roles, interaction patterns, and planned data interfaces for each Agent.

---

### Requirement 11: Testing Coverage

**User Story:** As a developer, I want automated tests for all major components, so that regressions are caught early and the correctness of each module can be verified independently.

#### Acceptance Criteria

1. THE System SHALL include a `tests/test_document_ingestion.py` file containing tests that verify: text extraction for each Supported_Format (PDF, DOCX, CSV, TXT), rejection of an invalid file format, and handling of an empty document.
2. THE System SHALL include a `tests/test_rag_pipeline.py` file containing tests that verify: Chunk generation from a non-empty text input, Embedding generation for a list of Chunks, vector indexing of a set of Embeddings, and save-then-load round-trip of the Vector_Store.
3. WHEN the full workflow test is executed — file upload → text extraction → chunking → embedding → FAISS indexing — THE System SHALL complete all stages without raising an unhandled exception and return a processing status of `completed`.
4. FOR ALL valid Document_Record inputs to the Chunker, the set of Chunks produced SHALL contain no empty strings (no-empty-chunk property).
5. FOR ALL non-empty Chunk lists processed by the Embedding_Generator, the number of returned Embeddings SHALL equal the number of input Chunks (embedding count invariant).
6. FOR ALL save-then-load cycles on the Vector_Store with at least one indexed Embedding, the count of vectors in the reloaded Index SHALL equal the count before saving (persistence round-trip property).
