from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    DirectoryLoader,
    TextLoader,
    UnstructuredMarkdownLoader,
    UnstructuredHTMLLoader
)
from langchain_community.document_loaders.pdf import PyPDFLoader
from langchain.schema import Document
import os
from typing import List, Dict
import json
from external_sources import ExternalDataSources
from datetime import datetime, timedelta

class RAGAgent:
    def __init__(self, knowledge_dir="knowledge"):
        self.knowledge_dir = knowledge_dir
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        self.vector_store = None
        self.external_sources = ExternalDataSources()
        self.last_update = None
        self.update_interval = timedelta(hours=24)  # Update external data every 24 hours
        self.initialize_knowledge_base()

    def should_update_external_data(self) -> bool:
        """Check if external data should be updated."""
        if not self.last_update:
            return True
        return datetime.now() - self.last_update > self.update_interval

    def get_loader_for_file(self, file_path: str):
        """Get the appropriate loader based on file extension."""
        ext = os.path.splitext(file_path)[1].lower()
        loaders = {
            '.txt': TextLoader,
            '.md': UnstructuredMarkdownLoader,
            '.html': UnstructuredHTMLLoader,
            '.htm': UnstructuredHTMLLoader,
            '.pdf': PyPDFLoader,
            '.json': TextLoader,  # We'll handle JSON specially
        }
        return loaders.get(ext)

    def process_json_file(self, file_path: str) -> str:
        """Process JSON files into a readable text format."""
        with open(file_path, 'r') as f:
            data = json.load(f)
        return json.dumps(data, indent=2)

    def load_documents(self) -> List[Document]:
        """Load documents from the knowledge directory with appropriate loaders."""
        documents = []
        
        if not os.path.exists(self.knowledge_dir):
            os.makedirs(self.knowledge_dir)
            return documents

        # Update external data if needed
        if self.should_update_external_data():
            self.external_sources.update_external_data()
            self.last_update = datetime.now()

        # First, try to load the resume specifically
        resume_path = os.path.join(self.knowledge_dir, "resume.md")
        if os.path.exists(resume_path):
            try:
                # Use TextLoader for resume to avoid NLTK issues
                loader = TextLoader(resume_path)
                docs = loader.load()
                documents.extend(docs)
                print(f"Successfully loaded resume from {resume_path}")
            except Exception as e:
                print(f"Error loading resume: {str(e)}")
                # Try a simpler approach if the loader fails
                try:
                    with open(resume_path, 'r') as f:
                        content = f.read()
                    documents.append(Document(
                        page_content=content,
                        metadata={"source": resume_path}
                    ))
                    print(f"Loaded resume using direct file reading")
                except Exception as e2:
                    print(f"Failed to load resume even with direct reading: {str(e2)}")

        # Then load all other documents
        for root, _, files in os.walk(self.knowledge_dir):
            for file in files:
                # Skip resume.md as we've already loaded it
                if file == "resume.md":
                    continue
                    
                file_path = os.path.join(root, file)
                loader_class = self.get_loader_for_file(file_path)
                
                if loader_class:
                    try:
                        if file.endswith('.json'):
                            # Handle JSON files specially
                            content = self.process_json_file(file_path)
                            documents.append(Document(
                                page_content=content,
                                metadata={"source": file_path}
                            ))
                        else:
                            # Use appropriate loader for other file types
                            loader = loader_class(file_path)
                            docs = loader.load()
                            documents.extend(docs)
                    except Exception as e:
                        print(f"Error loading {file_path}: {str(e)}")
                        # Try a simpler approach if the loader fails
                        try:
                            with open(file_path, 'r') as f:
                                content = f.read()
                            documents.append(Document(
                                page_content=content,
                                metadata={"source": file_path}
                            ))
                            print(f"Loaded {file_path} using direct file reading")
                        except Exception as e2:
                            print(f"Failed to load {file_path} even with direct reading: {str(e2)}")

        return documents

    def initialize_knowledge_base(self):
        """Initialize the knowledge base by loading and indexing documents."""
        documents = self.load_documents()

        if not documents:
            print("No documents loaded. Please add documents to the knowledge directory.")
            return

        # Split documents into chunks
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
        texts = text_splitter.split_documents(documents)
        print(f"Split {len(documents)} documents into {len(texts)} chunks")

        # Create vector store
        self.vector_store = FAISS.from_documents(texts, self.embeddings)
        print("Vector store created successfully")

    def process_query(self, query: str) -> dict:
        """Process a query and return relevant context."""
        if not self.vector_store:
            return {
                "query": query,
                "context": "No knowledge base available. Please add documents to the knowledge directory.",
                "relevant_docs": []
            }

        # Check if we need to update external data
        if self.should_update_external_data():
            self.external_sources.update_external_data()
            self.last_update = datetime.now()
            self.initialize_knowledge_base()

        # Retrieve relevant documents
        relevant_docs = self.vector_store.similarity_search(query, k=10)
        
        # Format the context more concisely
        formatted_docs = []
        seen_repos = set()  # Track seen repositories to avoid duplicates
        
        # First, look for resume content
        resume_content = None
        for doc in relevant_docs:
            if "resume.md" in doc.metadata.get("source", ""):
                resume_content = doc.page_content
                formatted_docs.append(f"RESUME:\n{resume_content}")
                break
        
        # Then process other documents
        for doc in relevant_docs:
            # Skip resume as we've already handled it
            if "resume.md" in doc.metadata.get("source", ""):
                continue
                
            # Clean and format the content
            content = doc.page_content
            
            # Handle GitHub repository data
            if '"type": "github_repository"' in content:
                try:
                    # Extract just the essential repository information
                    import json
                    # Find the first complete JSON object
                    start_idx = content.find("{")
                    if start_idx != -1:
                        # Find the matching closing brace
                        brace_count = 0
                        end_idx = start_idx
                        for i in range(start_idx, len(content)):
                            if content[i] == '{':
                                brace_count += 1
                            elif content[i] == '}':
                                brace_count -= 1
                                if brace_count == 0:
                                    end_idx = i + 1
                                    break
                        
                        if end_idx > start_idx:
                            json_str = content[start_idx:end_idx]
                            data = json.loads(json_str)
                            repo_name = data.get('name', '')
                            
                            # Skip if we've already seen this repository
                            if repo_name in seen_repos:
                                continue
                                
                            seen_repos.add(repo_name)
                            formatted_content = f"Repository: {repo_name} - {data.get('description', 'No description')} ({data.get('language', 'No language')})"
                            formatted_docs.append(formatted_content)
                        else:
                            # Try to extract repository name from the content
                            if '"name":' in content:
                                try:
                                    name_start = content.find('"name":') + 7
                                    name_end = content.find('"', name_start)
                                    if name_start > 6 and name_end > name_start:
                                        repo_name = content[name_start:name_end]
                                        if repo_name not in seen_repos:
                                            seen_repos.add(repo_name)
                                            formatted_docs.append(f"Repository: {repo_name}")
                                except:
                                    pass
                    else:
                        # Try to extract repository name from the content
                        if '"name":' in content:
                            try:
                                name_start = content.find('"name":') + 7
                                name_end = content.find('"', name_start)
                                if name_start > 6 and name_end > name_start:
                                    repo_name = content[name_start:name_end]
                                    if repo_name not in seen_repos:
                                        seen_repos.add(repo_name)
                                        formatted_docs.append(f"Repository: {repo_name}")
                            except:
                                pass
                except Exception as e:
                    print(f"Error parsing JSON: {str(e)}")
            else:
                # For other content, keep it as is
                formatted_docs.append(content)
        
        # If we didn't find the resume in the relevant docs, try to load it directly
        if not resume_content:
            resume_path = os.path.join(self.knowledge_dir, "resume.md")
            if os.path.exists(resume_path):
                try:
                    with open(resume_path, 'r') as f:
                        resume_content = f.read()
                    formatted_docs.insert(0, f"RESUME:\n{resume_content}")
                except Exception as e:
                    print(f"Error loading resume directly: {str(e)}")
        
        # Join the formatted documents
        context = "\n\n".join(formatted_docs)
        
        return {
            "query": query,
            "context": context,
            "relevant_docs": formatted_docs
        } 