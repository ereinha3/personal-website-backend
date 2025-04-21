from openai import OpenAI
from typing import Dict, List, Optional
import os
from dotenv import load_dotenv
import json

load_dotenv()

class LLMAgent:
    def __init__(self):
        # Initialize the OpenAI client
        try:
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not set")
            
            # Remove any quotes that might be present in the .env file
            api_key = api_key.strip("'").strip('"')
            
            print(f"API Key length: {len(api_key)}")  # Debug: Check API key length
            print(f"API Key prefix: {api_key[:7]}...")  # Debug: Show first few characters
            
            self.client = OpenAI(api_key=api_key)
            
            # Test the API key with a simple request
            try:
                self.client.models.list()
                print("Successfully connected to OpenAI API")
            except Exception as e:
                print(f"Error testing OpenAI API connection: {str(e)}")
                raise
            
            self.model = "gpt-3.5-turbo"  # Using GPT-3.5 for cost efficiency
            
        except Exception as e:
            print(f"Error initializing OpenAI client: {str(e)}")
            raise

    def generate_response(self, query: str, context: str) -> str:
        """Generate a response using the OpenAI API."""
        system_prompt = """You are my personal assistant, tasked with providing information about my professional background, 
        projects, experience, or any other requests that come in from my personal website. Use the provided context to answer questions accurately and concisely. 
        If the information isn't available in the context, say so clearly. 
        Focus on providing factual information from the context rather than making assumptions. You will always respond with first person as if I (Ethan Reinhart) was speaking. 
        Maintain a professional and friendly tone."""

        try:
            # Clean and format the context
            if len(context) > 4000:  # GPT-3.5 has a larger context window
                context = context[:4000] + "..."

            # Check if context contains JSON data and clean it up
            if '"type": "github_repository"' in context:
                context = self.clean_json_context(context)

            # Ensure we have some context
            if not context.strip():
                return "I apologize, but I don't have enough context to answer your question. Please try again."

            # Generate response
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"}
                ],
                temperature=0.3,  # Lower temperature for more focused responses
                max_tokens=1000,
                top_p=0.9
            )
            
            if not response.choices:
                return "I apologize, but I couldn't generate a response. Please try again."
                
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            error_message = str(e)
            if "insufficient_quota" in error_message or "429" in error_message:
                return "I apologize, but the service is temporarily unavailable due to API quota limitations. Please try again later or contact the administrator."
            print(f"Error generating response: {error_message}")
            return "I apologize, but I encountered an error while generating a response. Please try again."

    def clean_json_context(self, context: str) -> str:
        """Clean up JSON data in the context to make it more readable."""
        try:
            # Split the context into lines
            lines = context.split('\n')
            cleaned_lines = []
            
            for line in lines:
                # Skip lines that are just JSON formatting
                if line.strip() in ['{', '}', ',']:
                    continue
                    
                # Skip lines that are just JSON keys without values
                if ':' in line and line.strip().endswith(':'):
                    continue
                    
                # Clean up JSON key-value pairs
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip().strip('"')
                    value = value.strip().strip('",')
                    
                    # Skip empty values
                    if not value:
                        continue
                        
                    # Format as a readable line
                    cleaned_lines.append(f"{key}: {value}")
                else:
                    # Keep non-JSON lines
                    cleaned_lines.append(line)
            
            return '\n'.join(cleaned_lines)
        except Exception as e:
            print(f"Error cleaning JSON context: {str(e)}")
            return context

    def format_context(self, context_data: Dict) -> str:
        """Format the context data into a structured string for the LLM."""
        formatted_context = []
        
        # Add query
        formatted_context.append(f"Query: {context_data['query']}")
        
        # Add relevant documents
        if context_data['relevant_docs']:
            formatted_context.append("\nRelevant Information:")
            for i, doc in enumerate(context_data['relevant_docs'], 1):
                formatted_context.append(f"\nDocument {i}:\n{doc}")
        
        return "\n".join(formatted_context) 