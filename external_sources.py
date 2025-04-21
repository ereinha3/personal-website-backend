import os
from github import Github
from linkedin_api import Linkedin
from dotenv import load_dotenv
from typing import Dict, List, Optional
import json
from datetime import datetime

load_dotenv()

class ExternalDataSources:
    def __init__(self):
        self.github_token = os.getenv('GITHUB_TOKEN')
        self.linkedin_email = os.getenv('LINKEDIN_EMAIL')
        self.linkedin_password = os.getenv('LINKEDIN_PASSWORD')
        self.github_username = os.getenv('GITHUB_USERNAME')
        
        self.github_client = Github(self.github_token) if self.github_token else None
        self.linkedin_client = None
        if self.linkedin_email and self.linkedin_password:
            try:
                self.linkedin_client = Linkedin(self.linkedin_email, self.linkedin_password)
            except Exception as e:
                print(f"Failed to initialize LinkedIn client: {str(e)}")

    def get_github_data(self) -> List[Dict]:
        """Retrieve GitHub profile and repository information."""
        if not self.github_client or not self.github_username:
            return []

        data = []
        try:
            # Get user profile
            user = self.github_client.get_user(self.github_username)
            profile_data = {
                "type": "github_profile",
                "username": user.login,
                "name": user.name,
                "bio": user.bio,
                "location": user.location,
                "public_repos": user.public_repos,
                "followers": user.followers,
                "created_at": user.created_at.isoformat(),
                "updated_at": user.updated_at.isoformat()
            }
            data.append(profile_data)

            # Get repositories
            for repo in user.get_repos(sort="updated"):
                repo_data = {
                    "type": "github_repository",
                    "name": repo.name,
                    "description": repo.description,
                    "language": repo.language,
                    "stars": repo.stargazers_count,
                    "forks": repo.forks_count,
                    "created_at": repo.created_at.isoformat(),
                    "updated_at": repo.updated_at.isoformat(),
                    "url": repo.html_url,
                    "topics": repo.get_topics()
                }
                data.append(repo_data)

        except Exception as e:
            print(f"Error fetching GitHub data: {str(e)}")

        return data

    def get_linkedin_data(self) -> List[Dict]:
        """Retrieve LinkedIn profile information."""
        if not self.linkedin_client:
            return []

        data = []
        try:
            # Get profile data
            profile = self.linkedin_client.get_profile(self.linkedin_email)
            
            profile_data = {
                "type": "linkedin_profile",
                "name": profile.get('firstName', '') + ' ' + profile.get('lastName', ''),
                "headline": profile.get('headline'),
                "summary": profile.get('summary'),
                "location": profile.get('locationName'),
                "industry": profile.get('industry'),
                "experience": profile.get('experience', []),
                "education": profile.get('education', []),
                "skills": profile.get('skills', []),
                "languages": profile.get('languages', [])
            }
            data.append(profile_data)

        except Exception as e:
            print(f"Error fetching LinkedIn data: {str(e)}")

        return data

    def save_external_data(self, data: List[Dict], filename: str):
        """Save external data to a JSON file."""
        os.makedirs('knowledge/external', exist_ok=True)
        filepath = os.path.join('knowledge/external', filename)
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)

    def update_external_data(self):
        """Update all external data sources."""
        github_data = self.get_github_data()
        linkedin_data = self.get_linkedin_data()
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if github_data:
            self.save_external_data(github_data, f'github_data_{timestamp}.json')
        
        if linkedin_data:
            self.save_external_data(linkedin_data, f'linkedin_data_{timestamp}.json') 