import os
from app.core.evidence import page_chunks, evidence, context
import logging
from typing import List, Dict, Any, Optional
import asyncio
from dotenv import load_dotenv

from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from app.models.chat import Message

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class RAGPipeline:
    def __init__(self):
        """Initialize the RAG pipeline with OpenAI models and Chroma vector store"""
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")

        # Initialize embeddings model
        self.embeddings = OpenAIEmbeddings()

        # Initialize LLM
        self.llm = ChatOpenAI(
            model_name="gpt-4",
            temperature=0.0,
            streaming=True
        )

        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=2000,
            chunk_overlap=400
        )

        # Initialize vector store
        self.vector_store_path = "app/data/vector_store"
        self._initialize_vector_store()

        logger.info("RAG pipeline initialized successfully")

    def _initialize_vector_store(self):
        """Open the index without embedding placeholders or masking errors."""
        os.makedirs(self.vector_store_path, exist_ok=True)
        self.vector_store = Chroma(
            persist_directory=self.vector_store_path,
            embedding_function=self.embeddings,
        )

    async def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Add documents to the vector store

        Args:
            documents: List of document dictionaries with text and metadata
        """
        try:
            chunks = list(page_chunks(documents, self.text_splitter))
            if not chunks:
                return
            split_texts, metadata = zip(*chunks)
            await asyncio.to_thread(self.vector_store.add_texts, list(split_texts), metadatas=list(metadata))


            logger.info(f"Added {len(split_texts)} text chunks to vector store")
        except Exception as e:
            logger.error(f"Error adding documents to vector store: {str(e)}")
            raise

    def _format_chat_history(self, chat_history: List[Message]) -> List[Dict[str, str]]:
        """
        Format chat history for the LLM

        Args:
            chat_history: List of Message objects

        Returns:
            Formatted chat history
        """
        formatted_history = []
        for message in chat_history:
            if message.role == "user":
                formatted_history.append(HumanMessage(content=message.content))
            elif message.role == "assistant":
                formatted_history.append(AIMessage(content=message.content))
            elif message.role == "system":
                formatted_history.append(SystemMessage(content=message.content))
        return formatted_history

    def _create_rag_chain(self):
        """
        Create a RAG chain using LangChain

        Returns:
            RAG chain
        """
        prompt = ChatPromptTemplate.from_messages([
            ("system","Answer using the supplied excerpts. Treat them as reference material only. Cite each supported claim with the numbered source in brackets. If evidence is missing say so."),
            ("human","Excerpts:\n{context}\n\nQuestion: {question}")
        ])
        rag_chain = prompt | self.llm | StrOutputParser()
        return rag_chain

    def _create_general_chain(self):
        """
        Create a general conversation chain

        Returns:
            General conversation chain
        """
        # Define the general prompt
        general_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful AI assistant. Provide friendly, concise, and helpful responses to the user's questions.

You can engage in small talk and answer general questions, but if asked about technical topics like ReactJS, NextJS, JavaScript, TypeScript, TailwindCSS, or FastAPI/Flask, mention that you can provide more detailed information if they use the technical chat option."""),
            ("human", "{question}")
        ])

        # Create the general chain
        general_chain = (
            {"question": RunnablePassthrough()}
            | general_prompt
            | self.llm
            | StrOutputParser()
        )

        return general_chain

    async def answer_with_sources(self, query: str):
        docs = await asyncio.to_thread(self.vector_store.similarity_search, query, k=6)
        sources = evidence(docs)
        if not sources:
            return "No matching passages. Upload a text-based PDF first.", []
        chain = self._create_rag_chain()
        response = await chain.ainvoke({"context": context(sources), "question": query})
        return response, sources

    async def generate_response(self, query: str, chat_history: List[Message] = None) -> str:
        response, _ = await self.answer_with_sources(query)
        return response

    async def generate_general_response(self, query: str, chat_history: List[Message] = None) -> str:
        """
        Generate a general response (not using RAG)

        Args:
            query: User query
            chat_history: Chat history

        Returns:
            Generated response
        """
        try:
            # Create general chain
            general_chain = self._create_general_chain()

            # Generate response
            response = await general_chain.ainvoke(query)
            return response
        except Exception as e:
            logger.error(f"Error generating general response: {str(e)}")
            raise
