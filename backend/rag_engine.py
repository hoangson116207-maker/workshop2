import os

# Xử lý an toàn nếu thư viện chromadb hoặc pypdf chưa được cài đặt
try:
    import chromadb
    from pypdf import PdfReader
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("⚠️ Cảnh báo: 'chromadb' hoặc 'pypdf' chưa được cài đặt. Tính năng RAG sẽ bị tạm ngắt.")

db_client = None
collection = None

if CHROMADB_AVAILABLE:
    try:
        # Khởi tạo ChromaDB client lưu dữ liệu trên đĩa tại backend/chroma_db
        db_client = chromadb.PersistentClient(path="./chroma_db")
        collection = db_client.get_or_create_collection(name="company_knowledge")
    except Exception as e:
        print(f"⚠️ Lỗi khởi tạo ChromaDB: {e}")
        CHROMADB_AVAILABLE = False

def init_rag_pipeline(pdf_path: str = None):
    """Đọc file PDF, cắt chunk và lưu vào Vector DB nếu chưa có dữ liệu."""
    if not CHROMADB_AVAILABLE or collection is None:
        print("Bỏ qua RAG Ingestion do ChromaDB không khả dụng.")
        return

    try:
        if collection.count() > 0:
            print("Vector DB đã tồn tại dữ liệu. Bỏ qua Ingestion.")
            return

        if pdf_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            pdf_path = os.path.join(base_dir, "..", "data", "company_policy.pdf")

        if not os.path.exists(pdf_path):
            print(f"Không tìm thấy file {pdf_path}. Hãy tạo file mẫu để chạy RAG.")
            return

        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"

        # Cắt chunk đơn giản (500 ký tự, overlap 50)
        chunk_size = 500
        overlap = 50
        chunks = []
        
        for i in range(0, len(text), chunk_size - overlap):
            chunk = text[i:i + chunk_size].strip()
            if chunk:
                chunks.append(chunk)

        if chunks:
            ids = [f"doc_chunk_{i}" for i in range(len(chunks))]
            collection.add(
                documents=chunks,
                ids=ids
            )
            print(f"Đã lưu thành công {len(chunks)} chunks vào ChromaDB!")
    except Exception as e:
        print(f"⚠️ Lỗi trong quá trình nạp RAG pipeline: {e}")

def query_rag(query: str, n_results: int = 2) -> str:
    """Tra cứu dữ liệu liên quan từ Vector DB."""
    if not CHROMADB_AVAILABLE or collection is None or collection.count() == 0:
        return ""
    
    try:
        results = collection.query(
            query_texts=[query],
            n_results=n_results
        )
        docs = results.get("documents", [[]])[0]
        return "\n---\n".join(docs)
    except Exception as e:
        print(f"⚠️ Lỗi truy vấn RAG: {e}")
        return ""